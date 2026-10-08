"""Routers incluídos em /api.

Descoberta automática: todo módulo deste pacote que exponha um atributo `router`
(APIRouter) entra na lista. Assim, novas rotas não precisam editar este arquivo:
basta criar `adspy/api/routes/<nome>.py` com `router = APIRouter(...)`.
A ordem é alfabética pelo nome do módulo, com `health` sempre primeiro.
"""

from __future__ import annotations

import importlib
import pkgutil

from fastapi import APIRouter


def _discover() -> list[APIRouter]:
    encontrados: dict[str, APIRouter] = {}
    for info in pkgutil.iter_modules(__path__):
        if info.name.startswith("_"):
            continue
        module = importlib.import_module(f"{__name__}.{info.name}")
        router = getattr(module, "router", None)
        if isinstance(router, APIRouter):
            encontrados[info.name] = router
    ordem = sorted(encontrados, key=lambda n: (n != "health", n))
    return [encontrados[n] for n in ordem]


ROUTERS: list[APIRouter] = _discover()
