"""Tarefa `classify_sensitive` (plano v5, N1): gravação, precedência, filas e agregados no banco."""

from __future__ import annotations

import copy
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy import select

from adspy.collector.parse import iter_fixture
from adspy.enrich import snowball
from adspy.ingest.upsert import ingest_ads
from adspy.jobs import handlers
from adspy.jobs.scheduler import get_setting, set_setting
from adspy.lexicon import store
from adspy.lexicon import tasks as st
from adspy.lexicon.tasks import (
    VERSION_DONE_KEY,
    check_version,
    classify_creative_ids,
    enqueue_classify_sensitive,
    enqueue_for_landing,
    enqueue_reclassify,
    reclassify_chain,
)
from adspy.models import (
    Creative,
    CreativeSensitive,
    Job,
    LandingPage,
    LexiconTerm,
    MediaAsset,
    Page,
    Product,
)
from adspy.seeds.run import seed_lexicon

FIXTURES = Path(__file__).parent / "fixtures"
AGORA = datetime(2026, 10, 20, 12, 0, tzinfo=UTC)

DM = "Acabe com a disfunção erétil de vez. Resultado desde a primeira semana."
CALVICIE = "Queda de cabelo? Shampoo antiqueda"
# emagrecimento 0,6: duvidoso ("perdeu 15 quilos", o exemplo antigo, virou forte no N1b)
MEDIO = "Aprenda a controlar o apetite"
NEUTRO = "Receita de bolo de cenoura fofinho para o café da tarde"


@pytest.fixture(autouse=True)
def lexico_limpo():
    store.clear_cache()
    yield
    store.clear_cache()


@pytest.fixture(autouse=True)
def promovidas(monkeypatch):
    """A bola de neve é do N2: aqui só registra com que páginas foi chamada."""
    chamadas: list[list[int]] = []

    def _promote(session, page_ids, now):
        chamadas.append(list(page_ids))
        return len(page_ids)

    monkeypatch.setattr(snowball, "promote_sensitive_pages", _promote)
    return chamadas


def mk_page(s, n=1, **kw) -> Page:
    kw.setdefault("name", f"Página {n}")
    p = Page(page_id=f"pg{n}", **kw)
    s.add(p)
    s.flush()
    return p


def mk_landing(s, n=1, domain="loja.com", **kw) -> LandingPage:
    lp = LandingPage(url_key=f"lp{n}", first_url=f"https://{domain}/p{n}", domain=domain, **kw)
    s.add(lp)
    s.flush()
    return lp


def mk_product(s, key="loja.com/p1", **kw) -> Product:
    p = Product(product_key=key, domain="loja.com", **kw)
    s.add(p)
    s.flush()
    return p


def mk_creative(s, page, n=1, body=None, lp=None, product=None, **kw) -> Creative:
    kw.setdefault("is_active", True)
    kw.setdefault("qualified", True)
    kw.setdefault("display_format", "IMAGE")
    kw.setdefault("destination", "landing")
    kw.setdefault("language", "pt")
    c = Creative(
        creative_key=f"c{page.id}-{n}",
        page_id=page.id,
        landing_page_id=lp.id if lp else None,
        product_id=product.id if product else None,
        body_text=body,
        **kw,
    )
    s.add(c)
    s.flush()
    return c


def mk_thumb(s, c) -> MediaAsset:
    m = MediaAsset(creative_id=c.id, kind="thumb", status="ok", source_url="https://x/1.jpg")
    s.add(m)
    s.flush()
    return m


def mk_linha(s, c, **kw) -> CreativeSensitive:
    linha = CreativeSensitive(creative_id=c.id, **kw)
    s.add(linha)
    s.flush()
    return linha


def linha_de(s, c) -> CreativeSensitive | None:
    s.expire_all()
    return s.get(CreativeSensitive, c.id)


def jobs(s, kind: str) -> list[Job]:
    return s.scalars(select(Job).where(Job.kind == kind).order_by(Job.id)).all()


# --------------------------------------------------------------------------- gravação


def test_grava_sensivel_com_funil_bandeiras_e_agregados(db_session, promovidas):
    s = db_session
    pg = mk_page(s)
    outra = mk_page(s, 2)
    lp = mk_landing(s, store_platform="shopify")
    prod = mk_product(s)
    c = mk_creative(s, pg, body=DM, lp=lp, product=prod)
    neutro = mk_creative(s, outra, body=NEUTRO)

    stats = classify_creative_ids(s, [c.id, neutro.id], now=AGORA)

    assert stats["classified"] == 2 and stats["written"] == 1 and stats["sensivel"] == 1
    linha = linha_de(s, c)
    assert linha.method == "regra" and linha.status == "sensivel"
    assert linha.niches == ["desempenho_masculino"]
    assert linha.primary_niche == "desempenho_masculino" and linha.score == pytest.approx(1.0)
    assert linha.funnel_type == "loja"
    assert "promessa_cura" in linha.risk_flags and linha.do_not_model is True
    assert linha.lexicon_version == 0  # tabela vazia: semente em memória
    assert linha.classified_at == AGORA
    assert linha_de(s, neutro) is None
    assert (pg.sens_ads, pg.sens_niches) == (1, ["desempenho_masculino"])
    assert (outra.sens_ads, outra.sens_niches) == (0, [])
    assert prod.sens_niches == ["desempenho_masculino"]
    assert prod.sens_primary == "desempenho_masculino"
    assert lp.funnel_type == "loja" and lp.funnel_signals["loja"] and lp.sens_niches == []
    assert promovidas == [[pg.id]] and stats["promoted"] == 1


def test_nota_baixa_apaga_a_linha_da_regra_e_mantem_a_do_ocr(db_session):
    s = db_session
    pg = mk_page(s)
    sem_ocr = mk_creative(s, pg, 1, body=NEUTRO)
    com_ocr = mk_creative(s, pg, 2, body=NEUTRO)
    for c in (sem_ocr, com_ocr):
        mk_linha(s, c, niches=["calvicie"], primary_niche="calvicie", status="sensivel",
                 score=0.9, scores={"calvicie": 0.9})
    linha_ocr = s.get(CreativeSensitive, com_ocr.id)
    linha_ocr.ocr_at, linha_ocr.ocr_text = AGORA, "receita de bolo"
    s.flush()

    stats = classify_creative_ids(s, [sem_ocr.id, com_ocr.id], now=AGORA)

    assert stats["deleted"] == 1
    assert linha_de(s, sem_ocr) is None
    fica = linha_de(s, com_ocr)
    assert fica.status == "fora" and fica.niches == [] and fica.ocr_text == "receita de bolo"
    assert pg.sens_ads == 0


def test_texto_novo_atualiza_e_texto_igual_nao_regrava(db_session):
    s = db_session
    pg = mk_page(s)
    c = mk_creative(s, pg, body=CALVICIE)
    classify_creative_ids(s, [c.id], now=AGORA)
    assert linha_de(s, c).niches == ["calvicie"]
    assert "shampoo" in linha_de(s, c).formats

    c.body_text = DM
    s.flush()
    stats = classify_creative_ids(s, [c.id], now=AGORA + timedelta(hours=1))
    linha = linha_de(s, c)
    assert stats["written"] == 1 and linha.niches == ["desempenho_masculino"]
    assert linha.classified_at == AGORA + timedelta(hours=1)

    # nada mudou: não grava (nem `classified_at`)
    stats = classify_creative_ids(s, [c.id], now=AGORA + timedelta(hours=2))
    assert stats["classified"] == 1 and stats.get("written", 0) == 0
    assert linha_de(s, c).classified_at == AGORA + timedelta(hours=1)


def test_linha_manual_mantem_nicho_e_nota(db_session):
    s = db_session
    pg = mk_page(s)
    lp = mk_landing(s, store_platform="shopify")
    c = mk_creative(s, pg, body=CALVICIE, lp=lp)
    mk_linha(s, c, method="manual", niches=["emagrecimento"], primary_niche="emagrecimento",
             status="sensivel", score=0.9, scores={"emagrecimento": 0.9})

    classify_creative_ids(s, [c.id], now=AGORA)

    linha = linha_de(s, c)
    assert linha.method == "manual"
    assert linha.niches == ["emagrecimento"] and linha.primary_niche == "emagrecimento"
    assert linha.status == "sensivel" and linha.score == pytest.approx(0.9)
    assert linha.scores == {"emagrecimento": 0.9}
    # o resto a regra atualiza
    assert linha.funnel_type == "loja" and "shampoo" in linha.formats
    assert (pg.sens_ads, pg.sens_niches) == (1, ["emagrecimento"])


def test_linha_da_ia_fica_salvo_quando_a_regra_sozinha_da_sensivel(db_session):
    s = db_session
    pg = mk_page(s)
    duvidoso = mk_creative(s, pg, 1, body=MEDIO)
    forte = mk_creative(s, pg, 2, body=DM)
    item_ia = {"field": "ia", "kind": "ia", "niche": "emagrecimento", "flags": ["celebridade"]}
    mk_linha(s, duvidoso, method="ia", niches=["emagrecimento"], primary_niche="emagrecimento",
             status="sensivel", score=0.8, scores={"emagrecimento": 0.8}, matched=[item_ia],
             risk_flags=["celebridade"])
    item_forte = {"field": "ia", "kind": "ia", "niche": "emagrecimento",
                  "flags": ["deepfake_suspeito"]}
    mk_linha(s, forte, method="ia", niches=["emagrecimento"], primary_niche="emagrecimento",
             status="duvidoso", score=0.5, scores={"emagrecimento": 0.5}, matched=[item_forte],
             risk_flags=["deepfake_suspeito"])

    stats = classify_creative_ids(s, [duvidoso.id, forte.id], now=AGORA, cfg={"ai_enabled": True})

    fica = linha_de(s, duvidoso)
    assert fica.method == "ia" and fica.status == "sensivel"
    assert fica.niches == ["emagrecimento"] and fica.score == pytest.approx(0.8)
    assert item_ia in fica.matched and "celebridade" in fica.risk_flags
    assert fica.do_not_model is True
    assert fica.lexicon_version == 0
    troca = linha_de(s, forte)
    assert troca.method == "regra" and troca.status == "sensivel"
    assert troca.niches == ["desempenho_masculino"]
    assert item_forte in troca.matched and "deepfake_suspeito" in troca.risk_flags
    # decisão da IA não volta para a IA
    assert stats.get("ai_enqueued", 0) == 0 and jobs(s, st.AI_KIND) == []


# --------------------------------------------------------------------------- OCR e IA (N3)


def test_ocr_e_ia_so_com_a_configuracao_ligada(db_session):
    s = db_session
    pg = mk_page(s)
    c = mk_creative(s, pg, body=MEDIO)
    mk_thumb(s, c)

    stats = classify_creative_ids(s, [c.id], now=AGORA)
    assert stats["duvidoso"] == 1
    assert jobs(s, st.OCR_KIND) == [] and jobs(s, st.AI_KIND) == []

    set_setting(s, "sensitive_classify", {"ocr_enabled": True, "ai_enabled": True})
    stats = classify_creative_ids(s, [c.id], now=AGORA)
    assert stats["ocr_enqueued"] == 1 and stats["ai_enqueued"] == 1
    (ocr,) = jobs(s, st.OCR_KIND)
    assert (ocr.queue, ocr.payload, ocr.dedupe_key) == (
        "media", {"creative_id": c.id}, f"ocr_thumb:{c.id}"
    )
    (ia,) = jobs(s, st.AI_KIND)
    assert (ia.queue, ia.payload, ia.dedupe_key) == (
        "analyze", {"creative_id": c.id}, f"ai_classify_sensitive:{c.id}"
    )

    # de novo: o dedupe barra
    stats = classify_creative_ids(s, [c.id], now=AGORA)
    assert stats.get("ocr_enqueued", 0) == 0 and stats.get("ai_enqueued", 0) == 0
    assert len(jobs(s, st.OCR_KIND)) == 1 and len(jobs(s, st.AI_KIND)) == 1


def test_quem_vai_para_o_ocr(db_session):
    s = db_session
    pg = mk_page(s)
    sem_texto = mk_creative(s, pg, 1, body=None)
    forte = mk_creative(s, pg, 2, body=DM)
    sem_thumb = mk_creative(s, pg, 3, body=MEDIO)
    ja_lido = mk_creative(s, pg, 4, body=MEDIO)
    for c in (sem_texto, forte, ja_lido):
        mk_thumb(s, c)
    mk_linha(s, ja_lido, ocr_at=AGORA, ocr_text="")
    cfg = {"ocr_enabled": True, "ai_enabled": True}

    classify_creative_ids(s, [sem_texto.id, forte.id, sem_thumb.id, ja_lido.id], now=AGORA,
                          cfg=cfg)

    assert [j.payload["creative_id"] for j in jobs(s, st.OCR_KIND)] == [sem_texto.id]
    # IA: os duvidosos (com ou sem miniatura, com ou sem OCR feito)
    assert sorted(j.payload["creative_id"] for j in jobs(s, st.AI_KIND)) == [
        sem_thumb.id, ja_lido.id,
    ]


# --------------------------------------------------------------------------- agregados


def test_sens_ads_conta_qualificados_e_acompanhados(db_session):
    s = db_session
    pg = mk_page(s)
    prod = mk_product(s)
    a = mk_creative(s, pg, 1, body=DM, product=prod)
    b = mk_creative(s, pg, 2, body=DM, product=prod, qualified=False, sens_tracked=True,
                    destination="whatsapp")
    c = mk_creative(s, pg, 3, body=CALVICIE, product=prod, qualified=False,
                    destination="whatsapp")

    stats = classify_creative_ids(s, [a.id, b.id, c.id], now=AGORA)

    assert stats["sensivel"] == 3 and stats["pages"] == 1 and stats["products"] == 1
    assert pg.sens_ads == 2  # o terceiro não é qualificado nem acompanhado
    assert pg.sens_niches == ["desempenho_masculino", "calvicie"]
    assert prod.sens_niches == ["desempenho_masculino", "calvicie"]
    assert prod.sens_primary == "desempenho_masculino"


def test_pagina_de_venda_com_nicho_e_anuncio_que_desvia(db_session):
    s = db_session
    pg = mk_page(s)
    # a página diz o nicho com sobra (três conceitos fortes, N1b): isca, não loja com vários
    # produtos que cita o nicho de passagem
    lp = mk_landing(
        s, domain="x.com", vsl_player="vturb",
        title="Tratamento para disfunção erétil",
        text_excerpt="Chega de impotência sexual: volte a ter ereções firmes.",
    )
    c = mk_creative(s, pg, body=NEUTRO, lp=lp)

    stats = classify_creative_ids(s, [c.id], now=AGORA)

    assert stats["landings"] == 1
    assert lp.sens_niches == ["desempenho_masculino"] and lp.funnel_type == "vsl"
    linha = linha_de(s, c)
    assert linha.status == "sensivel" and linha.funnel_type == "vsl"
    assert "desvio_pagina" in linha.risk_flags and linha.do_not_model is True
    # segunda vez: a página não muda
    assert classify_creative_ids(s, [c.id], now=AGORA)["landings"] == 0


def test_contagem_de_uso_dos_termos(db_session):
    s = db_session
    seed_lexicon(s)
    s.commit()
    pg = mk_page(s)
    a = mk_creative(s, pg, 1, body=DM)
    b = mk_creative(s, pg, 2, body=DM)

    classify_creative_ids(s, [a.id, b.id], now=AGORA, count_hits=True)
    usados = s.scalars(select(LexiconTerm).where(LexiconTerm.hits_7d > 0)).all()
    assert usados and all(t.hits_7d == 2 and t.last_hit_at == AGORA for t in usados)
    assert linha_de(s, a).lexicon_version == store.get_version(s) >= 1

    # sem `count_hits` (reclassificação) não soma
    classify_creative_ids(s, [a.id], now=AGORA + timedelta(hours=1))
    s.expire_all()
    assert all(t.hits_7d == 2 for t in usados)

    # mais de 7 dias sem acerto: recomeça do zero
    for t in usados:
        t.hits_7d, t.last_hit_at = 50, AGORA - timedelta(days=8)
    s.flush()
    classify_creative_ids(s, [a.id], now=AGORA, count_hits=True)
    s.expire_all()
    assert all(t.hits_7d == 1 for t in usados)
    classify_creative_ids(s, [a.id], now=AGORA + timedelta(hours=1), count_hits=True)
    s.expire_all()
    assert all(t.hits_7d == 2 for t in usados)


# --------------------------------------------------------------------------- fila


def test_check_version_abre_a_reclassificacao_uma_vez(db_session):
    s = db_session
    assert check_version(s) is True
    (job,) = jobs(s, st.CLASSIFY_KIND)
    assert job.queue == "compute"
    assert job.payload == {"reclassify": True, "after_id": 0, "version": 0}
    assert get_setting(s, VERSION_DONE_KEY) == 0
    assert check_version(s) is False

    # léxico mudou, mas o pedido já é a reclassificação completa: não abre outra
    store.bump_lexicon_version(s)
    assert check_version(s, {"reclassify": True, "after_id": 0}) is False
    assert len(jobs(s, st.CLASSIFY_KIND)) == 1
    assert get_setting(s, VERSION_DONE_KEY) == 1


def test_enqueue_reclassify_dedupe(db_session):
    s = db_session
    assert enqueue_reclassify(s, 0, 3) is not None
    assert enqueue_reclassify(s, 0, 3) is None
    assert enqueue_reclassify(s, 10, 3) is not None
    assert [j.dedupe_key for j in jobs(s, st.CLASSIFY_KIND)] == [
        "classify_sensitive:all:3:0", "classify_sensitive:all:3:10",
    ]


def test_reclassify_chain_em_elos(db_session, monkeypatch):
    s = db_session
    monkeypatch.setattr(st, "RECLASSIFY_BATCH", 2)
    pg = mk_page(s)
    cs = [mk_creative(s, pg, n, body=DM) for n in range(1, 4)]

    total = reclassify_chain(s, 0, 0, commit=False)
    assert total["classified"] == 2
    (elo,) = jobs(s, st.CLASSIFY_KIND)
    assert elo.payload == {"reclassify": True, "after_id": cs[1].id, "version": 0}

    total = reclassify_chain(s, cs[1].id, 0, commit=False)
    assert total["classified"] == 1 and len(jobs(s, st.CLASSIFY_KIND)) == 1
    assert all(linha_de(s, c).status == "sensivel" for c in cs)

    # versão diferente da atual: a corrente velha para
    assert reclassify_chain(s, 0, 7, commit=False) == {}


def test_enqueue_classify_sensitive_em_blocos_e_dedupe(db_session, monkeypatch):
    s = db_session
    assert enqueue_classify_sensitive(s, [3, 1, 2, 2], count_hits=True) == 1
    (job,) = jobs(s, st.CLASSIFY_KIND)
    assert job.payload == {"creative_ids": [1, 2, 3], "count_hits": True}
    assert job.dedupe_key.startswith("classify_sensitive:ids:")
    assert enqueue_classify_sensitive(s, [1, 2, 3]) == 0  # mesmo bloco
    assert enqueue_classify_sensitive(s, []) == 0

    monkeypatch.setattr(st, "RECLASSIFY_BATCH", 2)
    assert enqueue_classify_sensitive(s, [10, 11, 12, 13, 14]) == 3
    assert [j.payload["creative_ids"] for j in jobs(s, st.CLASSIFY_KIND)][1:] == [
        [10, 11], [12, 13], [14],
    ]


def test_enqueue_for_landing(db_session):
    s = db_session
    pg = mk_page(s)
    lp = mk_landing(s)
    a = mk_creative(s, pg, 1, body=DM, lp=lp)
    b = mk_creative(s, pg, 2, body=DM, lp=lp)
    mk_creative(s, pg, 3, body=DM)
    assert enqueue_for_landing(s, lp.id) == 1
    (job,) = jobs(s, st.CLASSIFY_KIND)
    assert job.payload == {"creative_ids": sorted([a.id, b.id])}


def test_handler_registrado_e_executado(db_session):
    s = db_session
    handlers.load_all()
    tarefa = handlers.HANDLERS[st.CLASSIFY_KIND]
    pg = mk_page(s)
    a = mk_creative(s, pg, 1, body=DM)
    b = mk_creative(s, pg, 2, body=CALVICIE)
    s.commit()

    tarefa(s, {"creative_ids": [a.id]})
    assert linha_de(s, a).status == "sensivel" and linha_de(s, b) is None
    # a primeira execução viu a versão nova e abriu a reclassificação completa
    (job,) = jobs(s, st.CLASSIFY_KIND)
    assert job.payload["reclassify"] is True

    tarefa(s, {"reclassify": True, "after_id": 0})
    assert linha_de(s, b).niches == ["calvicie"]
    tarefa(s, {})  # payload vazio não quebra


# --------------------------------------------------------------------------- ingestão


def _bruto(base: dict, n: int, texto: str, link: str) -> dict:
    raw = copy.deepcopy(base)
    raw["ad_archive_id"] = raw["collation_id"] = f"99000{n}"
    snap = raw["snapshot"]
    snap.update(body={"text": texto}, link_url=link, title=None, caption=None,
                link_description=None, cards=[])
    return raw


def test_ingestao_acompanha_anuncio_sensivel_de_whatsapp(db_session):
    s = db_session
    base = next(
        r for r in iter_fixture(FIXTURES / "ads-br-501.jsonl")
        if r["snapshot"].get("display_format") == "IMAGE" and r["snapshot"].get("images")
    )
    sensivel = _bruto(base, 1, DM + " Chame no WhatsApp.", "https://wa.me/5511999990000")
    neutro = _bruto(base, 2, "Colchão magnético em promoção, chame no WhatsApp",
                    "https://wa.me/5511999990001")

    stats = ingest_ads(s, [sensivel, neutro], country="BR", now=AGORA)

    assert stats.sens_tracked == 1 and stats.sens_enqueued == 1
    acompanhado = s.scalar(select(Creative).where(Creative.creative_key == "990001"))
    fora = s.scalar(select(Creative).where(Creative.creative_key == "990002"))
    assert acompanhado.destination == "whatsapp"
    assert acompanhado.sens_tracked is True and acompanhado.qualified is False
    assert fora.sens_tracked is False and fora.qualified is False
    miniaturas = s.scalars(select(MediaAsset.creative_id).where(MediaAsset.kind == "thumb")).all()
    assert acompanhado.id in miniaturas and fora.id not in miniaturas
    (job,) = jobs(s, st.CLASSIFY_KIND)
    assert job.payload == {"creative_ids": sorted([acompanhado.id, fora.id]), "count_hits": True}
