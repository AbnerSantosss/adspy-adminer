"""Carga da semente do léxico (`seed_lexicon`) e cache por versão (`adspy.lexicon.store`)."""

from __future__ import annotations

import pytest
from sqlalchemy import func, select

from adspy.lexicon import store
from adspy.lexicon.static import static_lexicon
from adspy.models import LexiconTerm
from adspy.seeds.lexicon_sensitive import seed_rows
from adspy.seeds.run import _lexicon_key, seed_lexicon, seed_settings


@pytest.fixture(autouse=True)
def _cache_limpo():
    store.clear_cache()
    yield
    store.clear_cache()


def _chaves_unicas() -> int:
    return len(
        {_lexicon_key(r["dimension"], r["niche"], r["lang"], r["term"], r["kind"])
         for r in seed_rows()}
    )


def _total(session) -> int:
    return session.scalar(select(func.count()).select_from(LexiconTerm))


def _uma_linha(session, term: str) -> LexiconTerm:
    return session.scalars(
        select(LexiconTerm).where(LexiconTerm.term == term).order_by(LexiconTerm.id).limit(1)
    ).one()


def test_carga_cria_uma_linha_por_chave_e_e_idempotente(db_session):
    seed_settings(db_session)
    db_session.commit()
    assert store.get_version(db_session) == 0
    criadas = seed_lexicon(db_session)
    db_session.commit()
    assert criadas == _chaves_unicas() == _total(db_session)
    assert store.get_version(db_session) == 1
    assert seed_lexicon(db_session) == 0
    db_session.commit()
    assert _total(db_session) == criadas
    assert store.get_version(db_session) == 1  # nada mudou, a versão fica


def test_carga_sem_settings_grava_a_versao(db_session):
    seed_lexicon(db_session)
    db_session.commit()
    assert store.get_version(db_session) == 1


def test_carga_corrige_so_linhas_da_semente_ativas(db_session):
    seed_lexicon(db_session)
    db_session.commit()
    semente = _uma_linha(db_session, "emagrecer")
    usuario = _uma_linha(db_session, "mounjaro")
    inativa = _uma_linha(db_session, "calvicie")
    peso_original = semente.weight
    semente.weight = 0.01
    usuario.source, usuario.weight = "usuario", 0.02
    inativa.active, inativa.weight = False, 0.03
    db_session.commit()

    assert seed_lexicon(db_session) == 1
    db_session.commit()
    db_session.refresh(semente)
    db_session.refresh(usuario)
    db_session.refresh(inativa)
    assert semente.weight == pytest.approx(peso_original, abs=1e-4)
    assert usuario.weight == pytest.approx(0.02, abs=1e-4)
    assert inativa.weight == pytest.approx(0.03, abs=1e-4) and inativa.active is False
    assert store.get_version(db_session) == 2


def test_carga_recria_linha_apagada(db_session):
    seed_lexicon(db_session)
    db_session.commit()
    linha = _uma_linha(db_session, "emagrecer")
    db_session.delete(linha)
    db_session.commit()
    # linha apagada é recriada (a semente é a base); só desativar a mantém de fora
    assert seed_lexicon(db_session) == 1
    db_session.commit()
    assert _total(db_session) == _chaves_unicas()


def _linha(session, niche: str, lang: str, term: str) -> LexiconTerm:
    return session.scalars(
        select(LexiconTerm).where(
            LexiconTerm.niche == niche, LexiconTerm.lang == lang, LexiconTerm.term == term
        )
    ).one()


def test_carga_troca_o_tipo_no_lugar_e_mantem_id_collect_e_acertos(db_session):
    # banco de uma semente antiga: "impoten*" era forte; a semente nova (N1b) diz médio
    seed_lexicon(db_session)
    db_session.commit()
    linha = _linha(db_session, "desempenho_masculino", "pt", "impoten")
    assert linha.kind == "medio"
    id_original = linha.id
    linha.kind, linha.collect, linha.hits_7d = "forte", True, 7
    db_session.commit()
    versao = store.get_version(db_session)

    assert seed_lexicon(db_session) == 1
    db_session.commit()
    db_session.refresh(linha)
    assert (linha.id, linha.kind, linha.collect, linha.hits_7d, linha.active) == (
        id_original, "medio", True, 7, True,
    )
    assert _total(db_session) == _chaves_unicas()
    assert store.get_version(db_session) == versao + 1
    assert seed_lexicon(db_session) == 0


def test_carga_desativa_linha_da_semente_que_saiu_e_respeita_as_outras(db_session):
    seed_lexicon(db_session)
    db_session.commit()
    base = {"dimension": "nicho", "niche": "emagrecimento", "lang": "pt", "kind": "medio",
            "weight": 0.6}
    velha = LexiconTerm(**base, term="termo que saiu", display="termo que saiu")
    usuario = LexiconTerm(**base, term="termo do usuario", display="termo do usuario",
                          source="usuario")
    db_session.add_all([velha, usuario])
    db_session.commit()

    assert seed_lexicon(db_session) == 1
    db_session.commit()
    db_session.refresh(velha)
    db_session.refresh(usuario)
    assert velha.active is False
    assert usuario.active is True
    assert seed_lexicon(db_session) == 0


def test_carga_nao_transforma_negativo_em_positivo(db_session):
    seed_lexicon(db_session)
    db_session.commit()
    linha = _linha(db_session, "emagrecimento", "pt", "plataforma vibratoria")
    assert linha.kind == "negativo"
    linha.kind = "medio"  # positivo antigo com o mesmo texto
    db_session.commit()

    # o negativo da semente entra como linha nova e o positivo antigo é desativado
    assert seed_lexicon(db_session) == 2
    db_session.commit()
    db_session.refresh(linha)
    assert linha.kind == "medio" and linha.active is False
    assert _total(db_session) == _chaves_unicas() + 1


def test_load_lexicon_usa_a_semente_estatica_com_a_tabela_vazia(db_session):
    lex = store.load_lexicon(db_session)
    assert lex is static_lexicon()
    assert lex.version == 0


def test_load_lexicon_guarda_em_cache_ate_a_versao_mudar(db_session):
    seed_lexicon(db_session)
    db_session.commit()
    primeiro = store.load_lexicon(db_session)
    assert primeiro.version == 1
    ativas = db_session.scalar(
        select(func.count()).select_from(LexiconTerm).where(LexiconTerm.active.is_(True))
    )
    assert len(primeiro.entries) == ativas < _total(db_session)  # a semente traz inativas
    assert store.load_lexicon(db_session) is primeiro

    linha = _uma_linha(db_session, "emagrecer")
    linha.active = False
    store.bump_lexicon_version(db_session)
    db_session.commit()
    segundo = store.load_lexicon(db_session)
    assert segundo is not primeiro and segundo.version == 2
    assert len(segundo.entries) == len(primeiro.entries) - 1
    assert all(e.term_id != linha.id for e in segundo.entries)
