"""Configurações editáveis: leitura, ajuste, volta ao padrão e recálculo das notas.

Cada valor editável é um item com chave de caminho pontilhado (ver `adspy.settings_meta`), por
exemplo `badge_rules.campeao.any.0.min_days`. O PATCH grava na tabela `settings` (chave raiz
inteira, JSONB) e NÃO recalcula as notas sozinho: a tela chama `POST /settings/rescore` depois.
"""

from __future__ import annotations

import copy
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Body, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from adspy.api.routes._ai_http import AiHTTPException, ai_error_of
from adspy.db import get_db
from adspy.jobs.queue import enqueue
from adspy.jobs.scheduler import get_setting, set_setting
from adspy.modeling import llm
from adspy.modeling.providers import catalog
from adspy.models import Job, Setting
from adspy.schemas.settings import (
    AiKeyIn,
    AiKeyOut,
    AiKeyTestOut,
    AiModelOut,
    AiModelsLoadIn,
    AiModelsLoadOut,
    AiModelsOut,
    AiProviderIn,
    AiProviderOut,
    AiTaskOut,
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
    cross_errors,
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

    # pesos todos zerados deixariam a nota (ou o Opportunity Score) sem base de cálculo
    for raiz_pesos, nome in (
        ("score_weights", "da nota"),
        ("opportunity_weights", "do Opportunity Score"),
    ):
        if not any(m.root == raiz_pesos for m in mudancas):
            continue
        atual = _root_value(db, raiz_pesos)
        for m, v in mudancas.items():
            if m.root == raiz_pesos:
                set_path(atual, m.path, v)
        if sum(float(v or 0) for v in atual.values()) <= 0:
            raise HTTPException(
                status_code=422, detail=f"Pelo menos um peso {nome} precisa ser maior que zero."
            )
    # regras entre itens da mesma chave (nichos sensíveis: faixas de nota e fatias)
    for raiz in dict.fromkeys(m.root for m in mudancas if m.path):
        atual = _root_value(db, raiz)
        for m, v in mudancas.items():
            if m.root == raiz:
                set_path(atual, m.path, v)
        erros_cruzados = cross_errors(raiz, atual)
        if erros_cruzados:
            raise HTTPException(status_code=422, detail=" ".join(erros_cruzados))
    _apply(db, mudancas)
    if any(m.root == "fx_rates" for m in mudancas):  # carimba quando o câmbio foi mexido
        cambio = _root_value(db, "fx_rates")
        cambio["updated_at"] = datetime.now(UTC).isoformat(timespec="seconds")
        set_setting(db, "fx_rates", cambio)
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
                description=prov.description,
                capabilities=list(prov.capabilities),
                models=llm.available_models(pid),
                model=llm.model_name(provider=pid),
                free_model=prov.free_model,
                needs_key=prov.needs_key,
                local=prov.local,
                base_url=llm.base_url_for(pid),
                base_url_editable=prov.base_url_editable,
                configured=llm.has_credentials(pid),
                source=llm.key_source(provider=pid),
                masked=llm.mask_key(chave),
            )
        )
    rotas = llm.routing()
    tarefas = [
        AiTaskOut(id=t, label=rotulo, route=rotas[t], provider=llm.route_for(t))
        for t, rotulo in llm.TASKS.items()
    ]
    situacao = llm.status(db)
    chave = llm.resolved_key(provider=ativo)
    return AiKeyOut(
        configured=llm.has_credentials(ativo),
        source=llm.key_source(provider=ativo),
        masked=llm.mask_key(chave),
        model=llm.model_name(provider=ativo),
        provider=ativo,
        providers=fornecedores,
        switch_on=llm.switch_on(),
        enabled=situacao["enabled"],
        cap_usd=situacao["cap_usd"],
        spent_month_usd=situacao["spent_month_usd"],
        cap_reached=situacao["cap_reached"],
        tasks=tarefas,
    )


def _chave_invalida(provider: str) -> HTTPException:
    dica = llm.PROVIDERS[provider].key_hint
    return HTTPException(
        status_code=422,
        detail="Essa chave não parece válida. Copie a chave inteira do site do fornecedor "
        f"(as de {llm.PROVIDERS[provider].label} {dica}).",
    )


def _base_url_or_422(valor: str) -> str:
    try:
        return llm.normalize_base_url(valor)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


def _model_or_422(provider: str, modelo: str) -> str:
    modelo = modelo.strip()
    if modelo and not llm.model_allowed(provider, modelo):
        prov = llm.PROVIDERS[provider]
        if prov.free_model:
            detalhe = (
                f"Nome de modelo inválido para {prov.label}: {modelo}. Use letras, números e "
                ". _ : / @ + - (até 80 caracteres)."
            )
        else:
            detalhe = (
                f"Modelo desconhecido para {prov.label}: {modelo}. Use um de: "
                + ", ".join(llm.available_models(provider)) + "."
            )
        raise HTTPException(status_code=422, detail=detalhe)
    return modelo


def _dict_setting(db: Session, key: str) -> dict[str, Any]:
    valor = get_setting(db, key, {}) or {}
    return dict(valor) if isinstance(valor, dict) else {}


@router.get("/settings/ai-key", response_model=AiKeyOut)
def get_ai_key(db: Session = Depends(get_db)):
    """Situação da IA: fornecedor ativo, modelo e chaves (nunca devolve uma chave inteira)."""
    return _ai_key_out(db)


@router.put("/settings/ai-provider", response_model=AiKeyOut)
def put_ai_provider(body: AiProviderIn, db: Session = Depends(get_db)):
    """Escolhe o fornecedor da IA e, opcionalmente, o modelo e o endereço dele.

    `model`/`base_url` vazios voltam ao padrão; ausentes (null) ficam como estão. O endereço só
    é aceito nos fornecedores em que ele é editável (compatível com a OpenAI e Ollama).
    """
    provider = _provider_or_422(body.provider)
    if body.model is not None:
        modelo = _model_or_422(provider, body.model)
        modelos = _dict_setting(db, llm.MODEL_SETTING)
        if modelo:
            modelos[provider] = modelo
        else:
            modelos.pop(provider, None)
        set_setting(db, llm.MODEL_SETTING, modelos)
    if body.base_url is not None:
        if not llm.PROVIDERS[provider].base_url_editable:
            raise HTTPException(
                status_code=422,
                detail=f"O endereço de {llm.PROVIDERS[provider].label} é fixo e não pode ser "
                "trocado pela tela.",
            )
        url = _base_url_or_422(body.base_url)
        enderecos = _dict_setting(db, llm.BASE_URL_SETTING)
        if url:
            enderecos[provider] = url
        else:
            enderecos.pop(provider, None)
        set_setting(db, llm.BASE_URL_SETTING, enderecos)
    set_setting(db, llm.PROVIDER_SETTING, provider)
    db.commit()
    llm.refresh_db_key(db)
    return _ai_key_out(db)


@router.put("/settings/ai-key", response_model=AiKeyOut)
def put_ai_key(body: AiKeyIn, db: Session = Depends(get_db)):
    """Grava a chave do fornecedor no banco e liga a IA. Chave vazia remove a gravada."""
    provider = _provider_or_422(body.provider)
    prov = llm.PROVIDERS[provider]
    if not prov.needs_key:
        raise HTTPException(
            status_code=422, detail=f"{prov.label} roda no seu computador e não usa chave."
        )
    chave = body.key.strip()
    if not chave:
        return delete_ai_key(provider=provider, db=db)
    if not llm.looks_like_api_key(chave):
        raise _chave_invalida(provider)
    set_setting(db, prov.key_setting, chave)
    set_setting(db, llm.ENABLED_SETTING, True)  # quem cola a chave quer a IA ligada
    db.commit()
    llm.refresh_db_key(db)
    return _ai_key_out(db)


@router.delete("/settings/ai-key", response_model=AiKeyOut)
def delete_ai_key(provider: str | None = None, db: Session = Depends(get_db)):
    """Apaga a chave gravada pela tela. Se houver chave no `.env`, ela volta a valer."""
    provider = _provider_or_422(provider)
    key_setting = llm.PROVIDERS[provider].key_setting
    linha = db.get(Setting, key_setting) if key_setting else None
    if linha is not None:
        db.delete(linha)
        db.commit()
    llm.forget_db_key()
    return _ai_key_out(db)


def _check_or_raise(
    provider: str, chave: str, base_url: str | None = None, modelo: str | None = None
) -> dict[str, Any]:
    """Confere a chave no fornecedor (sem gastar) ou levanta o erro já no formato da tela."""
    prov = llm.PROVIDERS[provider]
    try:
        return llm.check_key(chave, provider, base_url=base_url, model=modelo)
    except Exception as exc:  # noqa: BLE001 - qualquer erro do fornecedor vira mensagem
        erro = llm.classify_error(
            exc, local=prov.local, base_url=base_url or llm.base_url_for(provider),
            secrets=[chave, *llm.known_secrets()],
        )
        if isinstance(erro, llm.LLMAuthError):
            raise AiHTTPException(
                400, "O fornecedor recusou a chave. Confira se copiou inteira.",
                {"ai_error": "chave"},
            ) from exc
        if isinstance(erro, llm.LLMCreditError):
            raise AiHTTPException(402, str(erro), {"ai_error": "saldo"}) from exc
        raise AiHTTPException(
            502, f"Não consegui falar com o fornecedor: {llm.redact(str(erro))[:300]}",
            {"ai_error": ai_error_of(erro)},
        ) from exc


def _models_out(db: Session, provider: str) -> AiModelsOut:
    guardado = llm.load_catalog(db, provider)
    return AiModelsOut(
        provider=provider,
        model=llm.model_name(provider=provider),
        fetched_at=guardado["fetched_at"],
        items=[AiModelOut.model_validate(i) for i in guardado["items"]],
    )


@router.get("/settings/ai-models", response_model=AiModelsOut)
def get_ai_models(provider: str | None = None, db: Session = Depends(get_db)):
    """Lista de modelos guardada para o fornecedor (vazia até a primeira carga)."""
    llm.refresh_db_key(db)
    return _models_out(db, _provider_or_422(provider))


@router.post("/settings/ai-models/load", response_model=AiModelsLoadOut)
def load_ai_models(
    body: AiModelsLoadIn | None = Body(default=None), db: Session = Depends(get_db)
):
    """Adiciona a chave (se veio uma) e carrega a lista de modelos do fornecedor. Não gasta.

    1. confere a chave no fornecedor (mesmos erros de `POST /settings/ai-key/test`);
    2. se a chave veio no corpo, grava e liga a IA;
    3. busca a lista de modelos e guarda. Se a lista não vier, a chave continua gravada e a
       resposta sai com `loaded: false` e a explicação em `message`.
    """
    llm.refresh_db_key(db)
    provider = _provider_or_422(body.provider if body else None)
    prov = llm.PROVIDERS[provider]
    chave_nova = body.key.strip() if body else ""
    chave = ""
    if prov.needs_key:
        chave = chave_nova or llm.resolved_key(provider=provider)
        if not chave:
            raise AiHTTPException(
                409, "Cole a chave do fornecedor para carregar os modelos.",
                {"ai_error": "desligada"},
            )
        if not llm.looks_like_api_key(chave):
            raise _chave_invalida(provider)
    resultado = _check_or_raise(provider, chave)

    gravou = bool(prov.needs_key and chave_nova)
    if gravou:
        set_setting(db, prov.key_setting, chave_nova)
        set_setting(db, llm.ENABLED_SETTING, True)  # quem cola a chave quer a IA ligada

    falha = ""
    try:
        itens = catalog.fetch(provider, llm.base_url_for(provider))
        if itens is None:  # sem catálogo público: os nomes que o teste de conexão devolveu
            itens = catalog.plain(resultado["models"])
    except Exception as exc:  # noqa: BLE001 - a chave já foi aceita; a lista é o que falhou
        itens = []
        falha = llm.redact(str(exc))[:200]
    carregou = bool(itens)
    if carregou:
        llm.save_catalog(db, provider, itens)
    db.commit()
    llm.refresh_db_key(db)

    lista = _models_out(db, provider)
    if prov.local:
        inicio = "Conectado."
    else:
        inicio = "Chave aceita e gravada." if gravou else "Chave aceita."
    if carregou:
        n = len(lista.items)
        quantos = "1 modelo carregado" if n == 1 else f"{n} modelos carregados"
        mensagem = f"{inicio} {quantos}."
    else:
        mensagem = (
            f"{inicio} Não consegui carregar a lista de modelos agora"
            + (f" ({falha})" if falha else "")
            + ". Tente de novo em instantes."
        )
    saldo = resultado.get("balance_usd")
    if saldo is not None:
        mensagem += f" Saldo no fornecedor: US$ {saldo:.2f}."
    return AiModelsLoadOut(
        provider=provider,
        model=lista.model,
        fetched_at=lista.fetched_at,
        items=lista.items,
        loaded=carregou,
        key_saved=gravou,
        message=mensagem,
        balance_usd=saldo,
    )


@router.post("/settings/ai-key/test", response_model=AiKeyTestOut)
def test_ai_key(body: AiKeyIn | None = Body(default=None), db: Session = Depends(get_db)):
    """Confere a conexão sem gastar: chave, endereço e modelo do corpo ou, se vazios, os em uso.

    Erros: 400 chave recusada (`ai_error` "chave"), 402 sem saldo ("saldo"), 502 fornecedor
    fora do ar ou outro erro ("rede"/"outro"), 409 sem chave para testar.
    """
    llm.refresh_db_key(db)
    provider = _provider_or_422(body.provider if body else None)
    prov = llm.PROVIDERS[provider]
    chave = ""
    if prov.needs_key:
        chave = (body.key.strip() if body else "") or llm.resolved_key(provider=provider)
        if not chave:
            raise AiHTTPException(409, "Nenhuma chave para testar.", {"ai_error": "desligada"})
        if not llm.looks_like_api_key(chave):
            raise _chave_invalida(provider)
    base_url = None
    if body is not None and body.base_url and prov.base_url_editable:
        base_url = _base_url_or_422(body.base_url)
    modelo = _model_or_422(provider, body.model) if body is not None and body.model else None
    resultado = _check_or_raise(provider, chave, base_url, modelo)
    modelo = resultado["model"]
    if prov.local:
        if resultado["model_available"]:
            mensagem = f"Conectado. Modelo {modelo} instalado."
        else:
            mensagem = (
                f"Conectado, mas o modelo {modelo} não está instalado. Rode “ollama pull "
                f"{modelo}” no computador ou escolha outro."
            )
    elif resultado["model_available"]:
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
    # categorias e oportunidade também (classify_categories encadeia score_opportunities)
    from adspy.scoring.opportunity_tasks import enqueue_classify

    job = enqueue(
        db,
        "compute",
        "score_creatives",
        {"all": True},
        dedupe_key=RESCORE_DEDUPE,
        priority=RESCORE_PRIORITY,
    )
    enqueue_classify(db, all_=True)
    db.commit()
    if job is not None:
        return RescoreOut(queued=True, job_id=job.id)
    existente = db.execute(
        select(Job.id)
        .where(Job.dedupe_key == RESCORE_DEDUPE, Job.status.in_(("pending", "running")))
        .order_by(Job.id.desc())
        .limit(1)
    ).scalar_one_or_none()
    return RescoreOut(queued=False, job_id=existente)
