"""Aplicação FastAPI: /api, /media e a interface compilada."""

from __future__ import annotations

import logging
import mimetypes
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from adspy.api.routes import ROUTERS
from adspy.config import settings, setup_logging

setup_logging()
log = logging.getLogger(__name__)

MENSAGENS_HTTP = {
    400: "Requisição inválida.",
    401: "Acesso não autorizado.",
    403: "Acesso negado.",
    404: "Não encontrado.",
    405: "Método não permitido.",
    409: "Conflito: a operação não pôde ser feita agora.",
    422: "Dados inválidos.",
    500: "Erro interno do servidor.",
    503: "Serviço indisponível.",
}

app = FastAPI(title="AdSpy")


@app.exception_handler(StarletteHTTPException)
async def http_error(request: Request, exc: StarletteHTTPException):
    detalhe = exc.detail
    # mensagens padrão do framework vêm em inglês: troca por português
    if not isinstance(detalhe, str) or detalhe in {"Not Found", "Method Not Allowed", ""}:
        detalhe = MENSAGENS_HTTP.get(exc.status_code, "Erro na requisição.")
    # campos extras do erro (ex.: `ai_error` dos erros de IA, ver api/routes/_ai_http.py)
    extra = getattr(exc, "extra", None) or {}
    return JSONResponse(status_code=exc.status_code, content={**extra, "detail": detalhe})


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    campos = ", ".join(
        ".".join(str(p) for p in e.get("loc", ()) if p != "body") or "corpo" for e in exc.errors()
    )
    return JSONResponse(status_code=422, content={"detail": f"Dados inválidos: {campos}."})


@app.exception_handler(Exception)
async def unexpected_error(request: Request, exc: Exception):
    log.exception("Erro não tratado em %s %s", request.method, request.url.path)
    return JSONResponse(status_code=500, content={"detail": MENSAGENS_HTTP[500]})


for router in ROUTERS:
    app.include_router(router, prefix="/api")


@app.api_route("/api/{rest:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
               include_in_schema=False)
def api_not_found(rest: str):
    return JSONResponse(status_code=404, content={"detail": "Rota da API não encontrada."})


# ---- arquivos de mídia ----
mimetypes.add_type("image/webp", ".webp")  # a imagem base não conhece .webp
mimetypes.add_type("video/mp4", ".mp4")
mimetypes.add_type("font/woff2", ".woff2")  # fonte Inter servida em /assets


# Miniaturas e vídeos são gravados uma vez por id e não mudam: o navegador pode guardar por 30 dias.
CACHE_MEDIA = "public, max-age=2592000, immutable"


class MediaFiles(StaticFiles):
    """StaticFiles que acrescenta `Cache-Control` longo ao que foi encontrado (200, 206 e 304).
    O 404 não passa por aqui, então não fica guardado."""

    def file_response(self, *args, **kwargs):
        resposta = super().file_response(*args, **kwargs)
        resposta.headers.setdefault("Cache-Control", CACHE_MEDIA)
        return resposta


def mount_media(application: FastAPI, media_dir: Path | str) -> bool:
    """Serve `media_dir` em /media. O StaticFiles do Starlette (>= 0.39) já responde a
    `Range` (206 com `Content-Range`, 416 fora da faixa, `Accept-Ranges: bytes`), que o player
    de vídeo precisa para avançar; `tests/test_media_range.py` prova isso. Sai sem montar se a
    pasta não existir. Devolve se montou.
    """
    pasta = Path(media_dir)
    if not pasta.is_dir():
        return False
    application.mount("/media", MediaFiles(directory=str(pasta)), name="media")
    return True


_media_dir = Path(settings.media_dir)
try:
    _media_dir.mkdir(parents=True, exist_ok=True)
except OSError as exc:  # fora do Docker o caminho padrão pode não ser gravável
    log.warning("Não foi possível criar %s: %s", _media_dir, exc)
mount_media(app, _media_dir)

# ---- interface compilada (frontend/dist) ----
_static_dir = Path(settings.static_dir)
_index = _static_dir / "index.html"

if _index.is_file():
    _assets = _static_dir / "assets"
    if _assets.is_dir():
        # Os arquivos de /assets levam hash no nome (Vite): versão nova, nome novo.
        # Cache longo é seguro.
        app.mount("/assets", MediaFiles(directory=str(_assets)), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa(full_path: str):
        candidato = (_static_dir / full_path).resolve()
        if full_path and candidato.is_file() and _static_dir.resolve() in candidato.parents:
            return FileResponse(candidato)
        # Sem cache: depois de recompilar a interface, o navegador pega a versão nova.
        return FileResponse(_index, headers={"Cache-Control": "no-cache"})
else:

    @app.get("/", include_in_schema=False)
    def raiz():
        return {
            "app": "AdSpy",
            "detail": "Interface ainda não compilada. A API está em /api e /docs.",
        }
