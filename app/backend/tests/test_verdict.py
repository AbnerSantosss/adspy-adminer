"""Veredito de modelagem (`adspy.modeling.verdict`): a regra em Python e a mesma regra em SQL."""

from __future__ import annotations

from itertools import product as combinacoes

from sqlalchemy import select

from adspy.modeling.compliance import GENERIC_REASON
from adspy.modeling.verdict import (
    BLOCKED,
    CAN,
    CAREFUL,
    REASON_LEAD,
    REASON_SERVICE,
    level_sql,
    verdict,
    verdicts_for,
)
from adspy.models import Creative, CreativeSensitive, Page, Product

_seq = {"n": 0}


def criativo(db, *, linha: dict | None = None, risco_do_produto: str | None = None) -> Creative:
    """Criativo mínimo; `linha` = campos de `creative_sensitive` (None = sem linha)."""
    _seq["n"] += 1
    n = _seq["n"]
    pagina = Page(page_id=f"vp{n}", name=f"Página {n}")
    db.add(pagina)
    db.flush()
    produto = None
    if risco_do_produto is not None:
        produto = Product(
            product_key=f"vprod{n}", domain=f"v{n}.com", title=f"P {n}", reg_risk=risco_do_produto
        )
        db.add(produto)
        db.flush()
    c = Creative(
        creative_key=f"vkey{n}",
        page_id=pagina.id,
        product_id=produto.id if produto else None,
        display_format="VIDEO",
        destination="site",
    )
    db.add(c)
    db.flush()
    if linha is not None:
        dados = {
            "creative_id": c.id,
            "niches": ["calvicie"],
            "subniches": [],
            "primary_niche": "calvicie",
            "score": 0.9,
            "status": "sensivel",
            "lexicon_version": 1,
        }
        dados.update(linha)
        db.add(CreativeSensitive(**dados))
        db.flush()
    return c


# --------------------------------------------------------------------------- regra em Python


def test_sem_nada_da_para_modelar():
    v = verdict()
    assert v == {"level": CAN, "label": "Dá para modelar", "reasons": []}


def test_loja_da_para_modelar():
    assert verdict(funnel_type="loja")["level"] == CAN


def test_nao_modelar_ganha_de_tudo_e_diz_o_motivo():
    v = verdict(do_not_model=True, risk_flags=["glp1", "promessa_cura"])
    assert v["level"] == BLOCKED
    assert v["label"] == "Não modelar"
    assert v["reasons"] == ["promessa de cura"]  # só as graves; glp1 não bloqueia


def test_nao_modelar_sem_bandeira_conhecida_usa_o_motivo_generico():
    assert verdict(do_not_model=True)["reasons"] == [GENERIC_REASON]
    assert verdict(do_not_model=True, risk_flags=["selo_orgao"])["reasons"] == [GENERIC_REASON]


def test_bandeira_que_nao_e_grave_nao_muda_o_veredito():
    """O risco regulatório saiu da regra: só a bandeira grave (`do_not_model`) bloqueia."""
    v = verdict(risk_flags=["glp1", "selo_orgao"])
    assert v == {"level": CAN, "label": "Dá para modelar", "reasons": []}


def test_telemedicina_pede_cuidado():
    v = verdict(funnel_type="telemedicina")
    assert v["level"] == CAREFUL
    assert v["reasons"] == [REASON_SERVICE]


def test_formulario_de_contato_pede_cuidado_e_whatsapp_nao():
    v = verdict(funnel_type="lead_form")
    assert v["level"] == CAREFUL
    assert v["reasons"] == [REASON_LEAD]
    assert verdict(funnel_type="whatsapp")["level"] == CAN


# --------------------------------------------------------------------------- Python x SQL


def test_regra_em_sql_e_em_python_batem(db_session):
    casos: list[tuple[Creative, dict]] = []
    for bloqueado, risco, funil, risco_produto in combinacoes(
        (False, True), (None, "baixo", "medio", "alto"),
        (None, "loja", "telemedicina", "lead_form", "whatsapp"),
        (None, "baixo", "medio", "alto"),
    ):
        linha = {"do_not_model": bloqueado, "reg_risk": risco, "funnel_type": funil}
        c = criativo(db_session, linha=linha, risco_do_produto=risco_produto)
        # o risco fica gravado na linha e no produto, mas não entra na regra
        casos.append((c, verdict(do_not_model=bloqueado, funnel_type=funil)))
    for risco_produto in (None, "baixo", "medio", "alto"):  # sem linha em creative_sensitive
        c = criativo(db_session, risco_do_produto=risco_produto)
        casos.append((c, verdict()))

    em_sql = dict(
        db_session.execute(
            select(Creative.id, level_sql())
            .select_from(Creative)
            .outerjoin(CreativeSensitive, CreativeSensitive.creative_id == Creative.id)
            .outerjoin(Product, Product.id == Creative.product_id)
            .where(Creative.id.in_([c.id for c, _ in casos]))
        ).all()
    )
    em_lote = verdicts_for(db_session, [c.id for c, _ in casos])
    assert {v["level"] for _, v in casos} == {CAN, CAREFUL, BLOCKED}
    for c, esperado in casos:
        assert em_sql[c.id] == esperado["level"], c.id
        assert em_lote[c.id] == esperado, c.id


def test_lote_vazio_nao_consulta(db_session):
    assert verdicts_for(db_session, []) == {}
