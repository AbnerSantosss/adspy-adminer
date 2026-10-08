"""Detecção de tecnologia da página de venda por assinaturas (plano-backend §8.2 e §8.4).

As assinaturas vêm da tabela `tech_signatures` (carga inicial em `seeds/data.py`). Cada uma tem
nome, categoria, padrão de texto e onde procurar: `html` (corpo da página) ou `url` (URL final).
A comparação é por trecho de texto, sem diferenciar maiúsculas de minúsculas.

Regra: por categoria (`checkout`, `info_platform`, `store_platform`, `vsl_player`) vale a primeira
assinatura que casar, na ordem da tabela (ordem do `id`). Pixels não competem: cada um é
verdadeiro ou falso.
"""

from __future__ import annotations

import time
from collections.abc import Sequence
from dataclasses import dataclass, field

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from adspy.models import TechSignature

CATEGORIES = ("checkout", "info_platform", "store_platform", "vsl_player")
PIXEL_CATEGORY = "pixel"
CACHE_TTL_S = 300.0


@dataclass(frozen=True)
class Signature:
    name: str
    category: str
    pattern: str  # já em minúsculas
    match_in: str  # "html" | "url"


@dataclass
class Detected:
    checkout: str | None = None
    info_platform: str | None = None
    store_platform: str | None = None
    vsl_player: str | None = None
    pixels: dict[str, bool] = field(default_factory=dict)

    @property
    def has_sales_funnel(self) -> bool:
        """Achou checkout, plataforma de infoproduto ou de loja (assinatura de venda)."""
        return bool(self.checkout or self.info_platform or self.store_platform)

    def merge_missing(self, other: Detected) -> None:
        """Completa só os campos vazios com o que `other` achou (pixels: união)."""
        for campo in CATEGORIES:
            if not getattr(self, campo) and getattr(other, campo):
                setattr(self, campo, getattr(other, campo))
        for nome, achou in other.pixels.items():
            self.pixels[nome] = bool(self.pixels.get(nome)) or bool(achou)


# --------------------------------------------------------------------------- carga com cache

_cache: dict = {"at": 0.0, "stamp": None, "items": []}


def invalidate_signatures() -> None:
    """Esvazia o cache (use depois de editar `tech_signatures`)."""
    _cache.update({"at": 0.0, "stamp": None, "items": []})


def load_signatures(session: Session, *, force: bool = False) -> list[Signature]:
    """Assinaturas ativas, em ordem de `id`. Cache por processo de 5 min, invalidado também
    quando a quantidade ou o maior `id` da tabela mudam."""
    stamp = session.execute(
        select(func.count(), func.coalesce(func.max(TechSignature.id), 0)).where(
            TechSignature.active.is_(True)
        )
    ).one()
    stamp = (stamp[0], stamp[1])
    agora = time.monotonic()
    if (
        not force
        and _cache["stamp"] == stamp
        and agora - _cache["at"] < CACHE_TTL_S
    ):
        return list(_cache["items"])
    linhas = session.execute(
        select(TechSignature).where(TechSignature.active.is_(True)).order_by(TechSignature.id)
    ).scalars()
    itens = [
        Signature(
            name=s.name,
            category=s.category,
            pattern=s.pattern.lower(),
            match_in=(s.match_in or "html").lower(),
        )
        for s in linhas
        if s.pattern
    ]
    _cache.update({"at": agora, "stamp": stamp, "items": itens})
    return list(itens)


# --------------------------------------------------------------------------- detecção


def detect(html: str | None, final_url: str | None, signatures: Sequence[Signature]) -> Detected:
    """Procura as assinaturas no HTML e na URL final."""
    corpo = (html or "").lower()
    url = (final_url or "").lower()
    achado = Detected()
    pixels: dict[str, bool] = {}
    for sig in signatures:
        alvo = url if sig.match_in == "url" else corpo
        casou = bool(alvo) and sig.pattern in alvo
        if sig.category == PIXEL_CATEGORY:
            chave = sig.name.lower()
            pixels[chave] = pixels.get(chave, False) or casou
        elif sig.category in CATEGORIES and casou and not getattr(achado, sig.category):
            setattr(achado, sig.category, sig.name)
    achado.pixels = pixels
    return achado
