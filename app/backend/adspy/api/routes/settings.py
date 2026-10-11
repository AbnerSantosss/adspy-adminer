"""Configurações editáveis: leitura, ajuste, volta ao padrão e recálculo das notas.

Cada valor editável é um item com chave de caminho pontilhado (ver `adspy.settings_meta`), por
exemplo `badge_rules.campeao.any.0.min_days`. O PATCH grava na tabela `settings` (chave raiz
inteira, JSONB) e NÃO recalcula as notas sozinho: a tela chama `POST /settings/rescore` depois.
"""

from __future__ import annotations

import copy
from typing import Any

from fastapi import APIRouter, Body, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from adspy.db import get_db
from adspy.jobs.queue import enqueue
from adspy.jobs.scheduler import get_setting, set_setting
from adspy.modeling import llm
from adspy.models import Job, Setting
from adspy.schemas.settings import (
    AiKeyIn,
    AiKeyOut,
    AiKeyTestOut,
    AiProviderIn,
    AiProviderOut,
    RescoreOut,
    SettingGroup,
    SettingItem,
    SettingsOut,
    SettingsReset,
)
from adspy.settings_meta import (
    GROUPS,
    META_BY_KEY,
    ROOTS,
    SETTINGS_META,
    SettingMeta,
    coerce,
    default_of,
    default_root,
    get_path,
    set_path,
)

router = APIRouter(tags=["configurações"])

RESCORE_DEDUPE = "score:all"
RESCORE_PRIORITY = 50


def _root_value(db: Session, root: str) -> Any:
    """Valor atual da chave raiz; cai no padrão se faltar ou não for do tipo esperado."""
    atual = get_setting(db, root)
    padrao = default_root(root)
    if atual is None or type(atual) is not type(padrao):
        return padrao
    return copy.deepcopy(atual)


def _item(meta: SettingMeta, roots: dict[str, Any]) -> SettingItem:
    padrao = default_of(meta)
    valor = get_path(roots[meta.root], meta.path, padrao) if meta.path else roots[meta.root]
    if valor is None:
        valor = padrao
    return SettingItem(
        key=meta.key,
        value=valor,
        default=padrao,
        label=meta.label,
        description=meta.description,
        group=meta.group,
        type=meta.type,
        unit=meta.unit,
        min=meta.min,
        max=meta.max,
        options=list(meta.options) if meta.options else None,
    )


def _snapshot(db: Session) -> SettingsOut:
    roots = {r: _root_value(db, r) for r in ROOTS}
    return SettingsOut(
        items=[_item(m, roots) for m in SETTINGS_META],
        groups=[SettingGroup(key=k, label=n) for k, n in GROUPS],
    )


def _apply(db: Session, mudancas: dict[SettingMeta, Any]) -> None:
    por_raiz: dict[str, Any] = {}
    for meta, valor in mudancas.items():
        if not meta.path:  # chave simples (ex.: collect_window)
            por_raiz[meta.root] = valor
            continue
        raiz = por_raiz.get(meta.root)
        if raiz is None:
            raiz = por_raiz[meta.root] = _root_value(db, meta.root)
        set_path(raiz, meta.path, valor)
    for root, valor in por_raiz.items():
        set_setting(db, root, valor)


@router.get("/settings", response_model=SettingsOut)
def get_settings(db: Session = Depends(get_db)):
    return _snapshot(db)


@router.patch("/settings", response_model=SettingsOut)
def patch_settings(body: dict[str, Any] = Body(...), db: Session = Depends(get_db)):
    erros: list[str] = []
    mudancas: dict[SettingMeta, Any] = {}
    for chave, valor in body.items():
        meta = META_BY_KEY.get(chave)
        if meta is None:
            erros.append(f"Configuração desconhecida: {chave}.")
            continue
        try:
            mudancas[meta] = coerce(meta, valor)
        except ValueError as exc:
            erros.append(f"{meta.label}: {exc}")
    if not body:
        erros.append("Nenhuma configuração informada.")
    if erros:
        raise HTTPException(status_code=422, detail=" ".join(erros))

    # os quatro pesos zerados deixariam a nota sem base de cálculo
    pesos = {m.key: v for m, v in mudancas.items() if m.root == "score_weights"}
    if pesos:
        atual = _root_value(db, "score_weights")
        for m, v in mudancas.items():
            if m.root == "score_weights":
                set_path(atual, m.path, v)
        if sum(float(v or 0) for v in atual.values()) <= 0:
            raise HTTPException(
                status_code=422, detail="Pelo menos um peso da nota precisa ser maior que zero."
            )
    _apply(db, mudancas)
    db.commit()
    return _snapshot(db)


@router.post("/settings/reset", response_model=SettingsOut)
def reset_settings(
    body: SettingsReset | None = Body(default=None), db: Session = Depends(get_db)
):
    chaves = body.keys if body and body.keys else None
    if chaves is None:
        for raiz in ROOTS:
            set_setting(db, raiz, default_root(raiz))
    else:
        desconhecidas = [k for k in chaves if k not in META_BY_KEY and k not in ROOTS]
        if desconhecidas:
            raise HTTPException(
                status_code=422,
                detail="Configuração desconhecida: " + ", ".join(desconhecidas) + ".",
            )
        mudancas: dict[SettingMeta, Any] = {}
        for k in chaves:
            if k in META_BY_KEY:
                alvos = [META_BY_KEY[k]]
            else:  # chave raiz: volta todos os itens dela
                alvos = [m for m in SETTINGS_META if m.root == k]
            for m in alvos:
                mudancas[m] = default_of(m)
        _apply(db, mudancas)
    db.commit()
    return _snapshot(db)


# ------------------------------------------------------------------ fornecedor e chave da IA


def _provider_or_422(valor: str | None) -> str:
    if valor is None:
        return llm.active_provider()
    if valor not in llm.PROVIDERS:
        raise HTTPException(
            status_code=422,
            detail="Fornecedor de IA desconhecido: " + valor + ". Use um de: "
            + ", ".join(llm.provider_ids()) + ".",
        )
    return valor


def _ai_key_out(db: Session) -> AiKeyOut:
    llm.refresh_db_key(db)
    ativo = llm.active_provider()
    fornecedores = []
    for pid, prov in llm.PROVIDERS.items():
        chave = llm.resolved_key(provider=pid)
        fornecedores.append(
            AiProviderOut(
                id=pid,
                label=prov.label,
                site=prov.site,
                key_hint=prov.key_hint,
                models=llm.available_models(pid),
                model=llm.model_name(provider=pid),
                configured=bool(chave),
                source=llm.key_source(provider=pid),
                masked=llm.mask_key(chave),
            )
        )
    chave = llm.resolved_key(provider=ativo)
    return AiKeyOut(
        configured=bool(chave),
        source=llm.key_source(provider=ativo),
        masked=llm.mask_key(chave),
        model=llm.model_name(provider=ativo),
        provider=ativo,
        providers=fornecedores,
    )


def _chave_invalida(provider: str) -> HTTPException:
    dica = llm.PROVIDERS[provider].key_hint
    return HTTPException(
        status_code=422,
        detail="Essa chave não parece válida. Copie a chave inteira do site do fornecedor "
        f"(as de {llm.PROVIDERS[provider].label} {dica}).",
    )


@router.get("/settings/ai-key", response_model=AiKeyOut)
def get_ai_key(db: Session = Depends(get_db)):
    """Situação da IA: fornecedor ativo, modelo e chaves (nunca devolve uma chave inteira)."""
    return _ai_key_out(db)


@router.put("/settings/ai-provider", response_model=AiKeyOut)
def put_ai_provider(body: AiProviderIn, db: Session = Depends(get_db)):
    """Escolhe o fornecedor da IA (e, opcionalmente, o modelo dele)."""
    provider = _provider_or_422(body.provider)
    set_setting(db, llm.PROVIDER_SETTING, provider)
    if body.model is not None:
        modelo = body.model.strip()
        if modelo and modelo not in llm.available_models(provider):
            raise HTTPException(
                status_code=422,
                detail=f"Modelo desconhecido para {llm.PROVIDERS[provider].label}: {modelo}. "
                "Use um de: " + ", ".join(llm.available_models(provider)) + ".",
            )
        modelos = get_setting(db, llm.MODEL_SETTING, {}) or {}
        if not isinstance(modelos, dict):
            modelos = {}
        if modelo:
            modelos[provider] = modelo
        else:
            modelos.pop(provider, None)
        set_setting(db, llm.MODEL_SETTING, modelos)
    db.commit()
    llm.refresh_db_key(db)
    return _ai_key_out(db)


@router.put("/settings/ai-key", response_model=AiKeyOut)
def put_ai_key(body: AiKeyIn, db: Session = Depends(get_db)):
    """Grava a chave do fornecedor no banco. Chave vazia remove a gravada (volta a do `.env`)."""
    provider = _provider_or_422(body.provider)
    chave = body.key.strip()
    if not chave:
        return delete_ai_key(provider=provider, db=db)
    if not llm.looks_like_api_key(chave):
        raise _chave_invalida(provider)
    set_setting(db, llm.PROVIDERS[provider].key_setting, chave)
    db.commit()
    llm.refresh_db_key(db)
    return _ai_key_out(db)


@router.delete("/settings/ai-key", response_model=AiKeyOut)
def delete_ai_key(provider: str | None = None, db: Session = Depends(get_db)):
    """Apaga a chave gravada pela tela. Se houver chave no `.env`, ela volta a valer."""
    provider = _provider_or_422(provider)
    linha = db.get(Setting, llm.PROVIDERS[provider].key_setting)
    if linha is not None:
        db.delete(linha)
        db.commit()
    llm.forget_db_key()
    return _ai_key_out(db)


@router.post("/settings/ai-key/test", response_model=AiKeyTestOut)
def test_ai_key(body: AiKeyIn | None = Body(default=None), db: Session = Depends(get_db)):
    """Confere a chave no fornecedor sem gastar: a informada no corpo ou, se vazia, a em uso."""
    llm.refresh_db_key(db)
    provider = _provider_or_422(body.provider if body else None)
    chave = (body.key.strip() if body else "") or llm.resolved_key(provider=provider)
    if not chave:
        raise HTTPException(status_code=409, detail="Nenhuma chave para testar.")
    if not llm.looks_like_api_key(chave):
        raise _chave_invalida(provider)
    try:
        resultado = llm.check_key(chave, provider)
    except Exception as exc:  # noqa: BLE001 - qualquer erro do fornecedor vira mensagem
        nome = type(exc).__name__
        if "Authentication" in nome or "401" in str(exc):
            raise HTTPException(
                status_code=400, detail="O fornecedor recusou a chave. Confira se copiou inteira."
            ) from exc
        raise HTTPException(
            status_code=502, detail=f"Não consegui falar com o fornecedor: {str(exc)[:200]}"
        ) from exc
    modelo = resultado["model"]
    if resultado["model_available"]:
        mensagem = f"Chave aceita. Modelo {modelo} disponível."
    else:
        mensagem = f"Chave aceita, mas o modelo {modelo} não está na lista do fornecedor."
    saldo = resultado.get("balance_usd")
    if saldo is not None:
        mensagem += f" Saldo no fornecedor: US$ {saldo:.2f}."
    return AiKeyTestOut(
        ok=True,
        message=mensagem,
        model=modelo,
        model_available=resultado["model_available"],
        provider=provider,
        balance_usd=saldo,
    )


@router.post("/settings/rescore", response_model=RescoreOut)
def rescore(db: Session = Depends(get_db)):
    job = enqueue(
        db,
        "compute",
        "score_creatives",
        {"all": True},
        dedupe_key=RESCORE_DEDUPE,
        priority=RESCORE_PRIORITY,
    )
    if job is not None:
        db.commit()
        return RescoreOut(queued=True, job_id=job.id)
    db.rollback()
    existente = db.execute(
        select(Job.id)
        .where(Job.dedupe_key == RESCORE_DEDUPE, Job.status.in_(("pending", "running")))
        .order_by(Job.id.desc())
        .limit(1)
    ).scalar_one_or_none()
    return RescoreOut(queued=False, job_id=existente)
