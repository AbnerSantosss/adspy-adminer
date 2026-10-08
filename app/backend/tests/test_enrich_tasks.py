"""Tarefas de enriquecimento: enrich_landing, revalidate_landings, fila e upsert (sem internet)."""

import io
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from PIL import Image
from sqlalchemy import func, select

from adspy.collector.parse import iter_fixture
from adspy.config import settings
from adspy.enrich import signatures as sg
from adspy.enrich import tasks as et
from adspy.enrich.landing import FetchResult
from adspy.enrich.tasks import (
    LandingFetchError,
    enqueue_revalidations,
    enrich_landing_page,
)
from adspy.ingest.upsert import ingest_ads
from adspy.jobs import handlers
from adspy.models import Creative, Job, LandingPage, Page, Product
from adspy.seeds.run import seed_tech_signatures

FIXTURES = Path(__file__).parent / "fixtures"
LANDING = FIXTURES / "landing"
AGORA = datetime(2026, 10, 5, 15, 0, tzinfo=UTC)


def html(nome: str) -> str:
    return (LANDING / f"{nome}.html").read_text(encoding="utf-8")


@pytest.fixture(autouse=True)
def assinaturas(db_session):
    sg.invalidate_signatures()
    seed_tech_signatures(db_session)
    db_session.commit()
    yield
    sg.invalidate_signatures()


@pytest.fixture
def media(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "media_dir", str(tmp_path))
    return tmp_path


def jpg_bytes(w=800, h=600) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (w, h), (200, 30, 30)).save(buf, format="JPEG")
    return buf.getvalue()


def fake_fetch(nome: str | None, final_url: str, status=200, error=None, calls=None):
    def _fetch(url: str) -> FetchResult:
        if calls is not None:
            calls.append(url)
        if error:
            return FetchResult(error=error)
        return FetchResult(
            final_url=final_url, status_code=status, html=html(nome) if nome else ""
        )

    return _fetch


def sem_json(url):  # Shopify sem JSON público
    return None


def mk_landing(s, url="https://trk.com/a?utm_source=fb", **kw) -> LandingPage:
    lp = LandingPage(url_key=f"k{url}", first_url=url, domain="trk.com", **kw)
    s.add(lp)
    s.flush()
    return lp


def mk_page(s, n=1, **kw) -> Page:
    p = Page(page_id=f"pg{n}", name=f"Página {n}", **kw)
    s.add(p)
    s.flush()
    return p


def mk_creative(s, page, lp, n=1, product=None, **kw) -> Creative:
    kw.setdefault("is_active", True)
    kw.setdefault("qualified", True)
    c = Creative(
        creative_key=f"c{page.id}-{n}",
        page_id=page.id,
        landing_page_id=lp.id,
        product_id=product.id if product else None,
        display_format="IMAGE",
        destination="landing",
        **kw,
    )
    s.add(c)
    s.flush()
    return c


def mk_product(s, key, lp=None, **kw) -> Product:
    p = Product(product_key=key, domain="trk.com", landing_page_id=lp.id if lp else None, **kw)
    s.add(p)
    s.flush()
    return p


# --------------------------------------------------------------------------- enrich_landing_page


def test_enrich_ok_preenche_landing_produto_e_imagem(db_session, media):
    lp = mk_landing(db_session)
    pg = mk_page(db_session)
    prov = mk_product(db_session, "trk.com/a", lp)
    mk_creative(db_session, pg, lp, product=prov, countries=["BR"])
    baixadas = []

    def baixa(url):
        baixadas.append(url)
        return jpg_bytes()

    res = enrich_landing_page(
        db_session,
        lp.id,
        fetch=fake_fetch("shopify", "https://loja-exemplo.com/products/oculos"),
        download_image=baixa,
        fetch_product_json=sem_json,
        now=AGORA,
    )
    assert res == "ok"
    assert lp.status == "ok" and lp.http_status == 200 and lp.last_checked_at == AGORA
    assert lp.final_url == "https://loja-exemplo.com/products/oculos"
    assert lp.domain == "loja-exemplo.com"
    assert lp.store_platform == "Shopify" and lp.pixels["meta"] is True
    assert lp.price == Decimal("197.90") and lp.currency == "BRL"
    assert lp.title == "Óculos Dobrável V4X"

    # produto definitivo pela URL final; o provisório (órfão) some
    produtos = db_session.execute(select(Product)).scalars().all()
    assert [p.product_key for p in produtos] == ["loja-exemplo.com/products/oculos"]
    prod = produtos[0]
    assert prod.price == Decimal("197.90") and prod.countries == ["BR"]
    cr = db_session.execute(select(Creative)).scalar_one()
    assert cr.product_id == prod.id

    # imagem do produto: 480 px, relativa a MEDIA_DIR
    assert baixadas and prod.image_path == f"products/{prod.id}.webp"
    with Image.open(media / prod.image_path) as im:
        assert im.format == "WEBP" and im.width == 480


def test_enrich_usa_json_publico_da_shopify(db_session, media):
    lp = mk_landing(db_session)
    dados = {
        "product": {
            "title": "Título do JSON",
            "image": {"src": "https://cdn.shopify.com/real.jpg"},
            "variants": [{"price": "120.00"}, {"price": "99.90"}],
        }
    }
    urls = []
    enrich_landing_page(
        db_session,
        lp.id,
        fetch=fake_fetch("shopify", "https://loja-exemplo.com/products/oculos"),
        download_image=lambda u: urls.append(u) or jpg_bytes(),
        fetch_product_json=lambda u: dados,
        now=AGORA,
    )
    assert lp.title == "Título do JSON"
    assert lp.price == Decimal("99.90") and lp.currency == "BRL"  # moeda vem da página
    assert urls == ["https://cdn.shopify.com/real.jpg"]


def test_enrich_pula_se_lida_ha_menos_de_7_dias_e_force_ignora(db_session, media):
    lp = mk_landing(db_session, status="ok", last_checked_at=AGORA - timedelta(days=3))
    chamadas = []
    f = fake_fetch("kiwify", "https://pay.kiwify.com.br/x", calls=chamadas)
    assert enrich_landing_page(db_session, lp.id, fetch=f, now=AGORA) == "skipped"
    assert chamadas == []
    assert enrich_landing_page(db_session, lp.id, fetch=f, now=AGORA, force=True) == "ok"
    assert chamadas and lp.info_platform == "Kiwify"
    # passados 7 dias, volta a ler sem force
    lp.last_checked_at = AGORA - timedelta(days=8)
    chamadas.clear()
    assert enrich_landing_page(db_session, lp.id, fetch=f, now=AGORA) == "ok"
    assert chamadas


def test_enrich_pagina_inexistente(db_session):
    assert enrich_landing_page(db_session, 999) == "missing"


def test_falha_de_rede_levanta_ate_a_ultima_tentativa(db_session):
    lp = mk_landing(db_session)
    f = fake_fetch(None, "", error="Falha de rede ao abrir a página: x")
    with pytest.raises(LandingFetchError):
        enrich_landing_page(db_session, lp.id, fetch=f, now=AGORA, final_attempt=False)
    assert lp.status == "pending"  # nada mudou

    res = enrich_landing_page(db_session, lp.id, fetch=f, now=AGORA, final_attempt=True)
    assert res == "failed"
    assert lp.status == "failed" and lp.last_checked_at == AGORA


def test_http_5xx_e_transitorio_mas_4xx_falha_direto(db_session):
    lp = mk_landing(db_session)
    f5 = fake_fetch(None, "https://trk.com/a", status=503)
    with pytest.raises(LandingFetchError):
        enrich_landing_page(db_session, lp.id, fetch=f5, now=AGORA, final_attempt=False)
    f4 = fake_fetch(None, "https://trk.com/a", status=404)
    res = enrich_landing_page(db_session, lp.id, fetch=f4, now=AGORA, final_attempt=False)
    assert res == "failed"
    assert lp.status == "failed" and lp.http_status == 404


def test_falha_final_nao_apaga_dados_de_pagina_ja_lida(db_session):
    lp = mk_landing(
        db_session, status="ok", checkout="Yampi", price=Decimal("10"),
        last_checked_at=AGORA - timedelta(days=9),
    )
    f = fake_fetch(None, "", error="Tempo esgotado")
    assert enrich_landing_page(db_session, lp.id, fetch=f, now=AGORA) == "failed"
    assert lp.status == "ok" and lp.checkout == "Yampi" and lp.price == Decimal("10")
    assert lp.last_checked_at == AGORA


def test_nao_sobrescreve_dado_com_vazio(db_session):
    lp = mk_landing(
        db_session, status="ok", title="Título antigo", price=Decimal("50"), currency="BRL",
        checkout="Yampi", pixels={"tiktok": True},
        last_checked_at=AGORA - timedelta(days=9),
    )
    enrich_landing_page(
        db_session, lp.id, fetch=fake_fetch("sem_assinatura", "https://trk.com/a"), now=AGORA
    )
    assert lp.checkout == "Yampi"  # a página nova não tem assinatura: mantém
    assert lp.price == Decimal("50") and lp.currency == "BRL"
    assert lp.pixels["tiktok"] is True and lp.pixels["meta"] is False
    assert lp.title != "Título antigo"  # título novo existe e vale


def test_dois_criativos_com_utm_diferentes_caem_no_mesmo_produto(db_session, media):
    lp1 = mk_landing(db_session, url="https://trk.com/a?utm_source=fb&utm_campaign=1")
    lp2 = mk_landing(db_session, url="https://trk.com/a?utm_source=fb&utm_campaign=2")
    pg = mk_page(db_session)
    p1 = mk_product(db_session, "trk.com/a?utm_campaign=1", lp1)
    p2 = mk_product(db_session, "trk.com/a?utm_campaign=2", lp2)
    mk_creative(db_session, pg, lp1, 1, product=p1)
    mk_creative(db_session, pg, lp2, 2, product=p2)
    final = "https://loja-exemplo.com/products/oculos"
    for lp in (lp1, lp2):
        enrich_landing_page(
            db_session, lp.id, fetch=fake_fetch("shopify", final),
            download_image=lambda u: jpg_bytes(), fetch_product_json=sem_json, now=AGORA,
        )
    produtos = db_session.execute(select(Product)).scalars().all()
    assert len(produtos) == 1
    ids = {c.product_id for c in db_session.execute(select(Creative)).scalars()}
    assert ids == {produtos[0].id}


def test_reapontamento_preserva_favorito_e_titulo_editado(db_session):
    lp = mk_landing(db_session)
    pg = mk_page(db_session)
    prov = mk_product(db_session, "trk.com/a", lp, favorite=True, niche="Saúde", title="Meu nome")
    mk_creative(db_session, pg, lp, product=prov)
    enrich_landing_page(
        db_session, lp.id, fetch=fake_fetch("kiwify", "https://pay.kiwify.com.br/AbC"),
        now=AGORA, download_image=lambda u: jpg_bytes(),
    )
    prod = db_session.execute(select(Product)).scalar_one()
    assert prod.product_key == "pay.kiwify.com.br/AbC" or "kiwify" in prod.product_key
    assert prod.favorite is True and prod.niche == "Saúde"
    assert prod.price == Decimal("1497.00")


def test_titulo_do_produto_editado_a_mao_nao_e_sobrescrito(db_session):
    lp = mk_landing(db_session, title="Título lido antes")
    pg = mk_page(db_session)
    prod = mk_product(db_session, "pay.kiwify.com.br/AbC", lp, title="Nome do usuário")
    mk_creative(db_session, pg, lp, product=prod)
    enrich_landing_page(
        db_session, lp.id, fetch=fake_fetch("kiwify", "https://pay.kiwify.com.br/AbC"), now=AGORA,
    )
    db_session.refresh(prod)
    assert prod.title == "Nome do usuário"


def test_imagem_que_falha_nao_derruba_a_tarefa(db_session, media):
    lp = mk_landing(db_session)

    def quebra(url):
        raise OSError("sem rede")

    res = enrich_landing_page(
        db_session, lp.id, fetch=fake_fetch("shopify", "https://loja-exemplo.com/products/o"),
        download_image=quebra, fetch_product_json=sem_json, now=AGORA,
    )
    assert res == "ok"
    assert db_session.execute(select(Product)).scalar_one().image_path is None


def test_imagem_ja_baixada_nao_e_baixada_de_novo_sem_force(db_session, media):
    lp = mk_landing(db_session)
    n = []
    kw = dict(
        fetch=fake_fetch("shopify", "https://loja-exemplo.com/products/o"),
        download_image=lambda u: n.append(u) or jpg_bytes(),
        fetch_product_json=sem_json,
    )
    enrich_landing_page(db_session, lp.id, now=AGORA, **kw)
    enrich_landing_page(db_session, lp.id, now=AGORA, force=True, **kw)
    assert len(n) == 2  # force baixa de novo
    lp.last_checked_at = AGORA - timedelta(days=9)
    enrich_landing_page(db_session, lp.id, now=AGORA, **kw)
    assert len(n) == 2  # sem force: imagem existente fica


# --------------------------------------------------------------------------- bola de neve integrada


def test_enrich_promove_a_pagina_anunciante_com_funil(db_session):
    lp = mk_landing(db_session)
    pg = mk_page(db_session, tracking="none")
    mk_creative(db_session, pg, lp)
    enrich_landing_page(
        db_session, lp.id, fetch=fake_fetch("kiwify", "https://pay.kiwify.com.br/AbC"), now=AGORA,
        download_image=lambda u: jpg_bytes(),
    )
    assert pg.tracking == "auto" and pg.next_collect_at == AGORA


def test_enrich_sem_funil_nao_promove(db_session):
    lp = mk_landing(db_session)
    pg = mk_page(db_session, tracking="none")
    mk_creative(db_session, pg, lp)
    enrich_landing_page(
        db_session, lp.id, fetch=fake_fetch("sem_assinatura", "https://receitas.com.br/bolo"),
        now=AGORA,
    )
    assert pg.tracking == "none"


# --------------------------------------------------------------------------- fila e handlers


def test_handlers_registrados():
    handlers.load_all()
    for kind in ("enrich_landing", "revalidate_landings", "render_landing"):
        assert kind in handlers.HANDLERS


def test_handler_enrich_landing_na_ultima_tentativa_marca_failed(db_session, monkeypatch):
    lp = mk_landing(db_session)
    monkeypatch.setattr(
        et, "fetch_landing", fake_fetch(None, "", error="Tempo esgotado ao abrir a página.")
    )
    # sem Job em execução: considerada última tentativa
    et.enrich_landing(db_session, {"landing_page_id": lp.id})
    assert lp.status == "failed"


def test_handler_enrich_landing_com_tentativas_sobrando_levanta(db_session, monkeypatch):
    lp = mk_landing(db_session)
    db_session.add(
        Job(
            queue="enrich", kind="enrich_landing", payload={"landing_page_id": lp.id},
            status="running", attempts=0, max_attempts=3,
        )
    )
    db_session.flush()
    monkeypatch.setattr(et, "fetch_landing", fake_fetch(None, "", error="Falha de rede"))
    with pytest.raises(LandingFetchError):
        et.enrich_landing(db_session, {"landing_page_id": lp.id})
    assert lp.status == "pending"

    db_session.execute(Job.__table__.update().values(attempts=2))
    et.enrich_landing(db_session, {"landing_page_id": lp.id})  # 3ª tentativa: marca failed
    assert lp.status == "failed"


def test_handler_enrich_landing_aceita_force(db_session, monkeypatch):
    lp = mk_landing(db_session, status="ok", last_checked_at=datetime.now(UTC))
    chamadas = []
    monkeypatch.setattr(
        et, "fetch_landing", fake_fetch("kiwify", "https://pay.kiwify.com.br/x", calls=chamadas)
    )
    et.enrich_landing(db_session, {"landing_page_id": lp.id})
    assert chamadas == []
    et.enrich_landing(db_session, {"landing_page_id": lp.id, "force": True})
    assert chamadas


# --------------------------------------------------------------------------- revalidação


def test_enqueue_revalidations_so_ativas_qualificadas_e_vencidas(db_session):
    pg = mk_page(db_session)
    vencida = mk_landing(db_session, url="https://a.com/1", status="ok",
                         last_checked_at=AGORA - timedelta(days=8))
    nunca = mk_landing(db_session, url="https://a.com/2")
    recente = mk_landing(db_session, url="https://a.com/3", status="ok",
                         last_checked_at=AGORA - timedelta(days=2))
    sem_qualif = mk_landing(db_session, url="https://a.com/4")
    inativa = mk_landing(db_session, url="https://a.com/5")
    mk_creative(db_session, pg, vencida, 1)
    mk_creative(db_session, pg, nunca, 2)
    mk_creative(db_session, pg, recente, 3)
    mk_creative(db_session, pg, sem_qualif, 4, qualified=False)
    mk_creative(db_session, pg, inativa, 5, is_active=False)

    assert enqueue_revalidations(db_session, AGORA) == 2
    jobs = db_session.execute(select(Job).order_by(Job.id)).scalars().all()
    assert {j.payload["landing_page_id"] for j in jobs} == {vencida.id, nunca.id}
    assert all(j.queue == "enrich" and j.kind == "enrich_landing" for j in jobs)
    assert {j.dedupe_key for j in jobs} == {
        f"enrich_landing:{vencida.id}",
        f"enrich_landing:{nunca.id}",
    }
    # repetir não duplica (dedupe)
    assert enqueue_revalidations(db_session, AGORA) == 0


def test_handler_revalidate_landings(db_session):
    pg = mk_page(db_session)
    lp = mk_landing(db_session)
    mk_creative(db_session, pg, lp)
    et.revalidate_landings(db_session, {})
    assert db_session.scalar(select(func.count()).select_from(Job)) == 1


# --------------------------------------------------------------------------- upsert enfileira


def contar_enrich(s) -> int:
    return s.scalar(select(func.count()).select_from(Job).where(Job.kind == "enrich_landing"))


@pytest.fixture(scope="module")
def raws_pagina():
    return list(iter_fixture(FIXTURES / "page-varejo-original-42.jsonl"))


def test_upsert_enfileira_enrich_landing_uma_vez_por_landing(db_session, raws_pagina):
    stats = ingest_ads(db_session, raws_pagina, country="BR", now=AGORA)
    n_landing = db_session.scalar(select(func.count()).select_from(LandingPage))
    jobs = db_session.execute(select(Job).where(Job.kind == "enrich_landing")).scalars().all()
    assert n_landing > 0 and len(jobs) == n_landing
    assert stats.enrich_enqueued == n_landing
    assert all(j.queue == "enrich" and j.priority == 50 for j in jobs)
    assert {j.dedupe_key for j in jobs} == {
        f"enrich_landing:{i}" for i in db_session.scalars(select(LandingPage.id))
    }
    # segunda ingestão: nenhuma tarefa nova
    segunda = ingest_ads(db_session, raws_pagina, country="BR", now=AGORA + timedelta(hours=1))
    assert segunda.enrich_enqueued == 0
    assert contar_enrich(db_session) == n_landing


def test_upsert_nao_enfileira_para_landing_ja_lida(db_session, raws_pagina):
    ingest_ads(db_session, raws_pagina, country="BR", now=AGORA)
    db_session.execute(Job.__table__.delete())
    db_session.execute(LandingPage.__table__.update().values(status="ok"))
    db_session.commit()
    segunda = ingest_ads(db_session, raws_pagina, country="BR", now=AGORA + timedelta(hours=1))
    assert segunda.enrich_enqueued == 0
    assert contar_enrich(db_session) == 0
