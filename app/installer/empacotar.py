# -*- coding: utf-8 -*-
"""Monta o app_bundle.zip que vai embutido no executável.

Uso: python empacotar.py <pasta app> <saida.zip> <versao>
Entra: backend (sem testes e caches), frontend/dist, db, icone, docker-compose.yml,
.env.example, abrir.cmd, tasks.ps1, README.md e um VERSAO.txt.
Fica de fora: .env, data/, node_modules, código-fonte do frontend.
"""

from __future__ import annotations

import sys
import zipfile
from pathlib import Path

PASTAS = ["backend", "frontend/dist", "db", "icone"]
ARQUIVOS = ["docker-compose.yml", ".env.example", "abrir.cmd", "tasks.ps1", "README.md"]
IGNORAR_PARTES = {"__pycache__", ".pytest_cache", ".ruff_cache", "tests", "node_modules", ".venv"}
IGNORAR_SUFIXOS = {".pyc", ".pyo"}


def main() -> int:
    app = Path(sys.argv[1]).resolve()
    saida = Path(sys.argv[2]).resolve()
    versao = sys.argv[3] if len(sys.argv) > 3 else "sem-versao"
    dist = app / "frontend" / "dist"
    if not (dist / "index.html").exists():
        print(f"ERRO: {dist} não tem index.html. Rode `npm run build` em app/frontend antes.")
        return 1
    saida.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    with zipfile.ZipFile(saida, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for rel in ARQUIVOS:
            arq = app / rel
            if not arq.exists():
                print(f"ERRO: faltou {arq}")
                return 1
            z.write(arq, rel)
            n += 1
        for rel in PASTAS:
            base = app / rel
            if not base.exists():
                print(f"ERRO: faltou a pasta {base}")
                return 1
            for arq in sorted(base.rglob("*")):
                if not arq.is_file():
                    continue
                partes = set(arq.relative_to(app).parts)
                if partes & IGNORAR_PARTES or arq.suffix in IGNORAR_SUFIXOS:
                    continue
                z.write(arq, arq.relative_to(app).as_posix())
                n += 1
        z.writestr("VERSAO.txt", versao + "\n")
    print(f"OK: {saida} com {n} arquivos, {saida.stat().st_size / 1_048_576:.1f} MB, versão {versao}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
