"""Léxico do banco (`lexicon_terms`), em cache por versão (plano v5, N0).

`settings.lexicon_version` sobe a cada mudança no léxico (carga da semente, termo aceito,
termo editado). `load_lexicon(session)` só relê a tabela quando a versão muda; com a tabela
vazia (banco novo antes da semente), usa a semente estática.
"""

from __future__ import annotations

import threading

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from adspy.lexicon.match import Lexicon, compile_lexicon
from adspy.lexicon.normalize import set_vocabulary
from adspy.lexicon.static import static_lexicon
from adspy.models import LexiconTerm, Setting

VERSION_KEY = "lexicon_version"

_lock = threading.Lock()
_cache: Lexicon | None = None


def clear_cache() -> None:
    """Esquece o léxico em memória (o próximo `load_lexicon` relê o banco)."""
    global _cache
    with _lock:
        _cache = None
    set_vocabulary(None)


def get_version(session: Session) -> int:
    """Versão atual do léxico (0 quando ainda não foi gravada)."""
    valor = session.scalar(select(Setting.value).where(Setting.key == VERSION_KEY))
    try:
        return int(valor or 0)
    except (TypeError, ValueError):
        return 0


def load_lexicon(session: Session) -> Lexicon:
    """Léxico ativo do banco, compilado e guardado até a versão mudar."""
    global _cache
    versao = get_version(session)
    atual = _cache
    if atual is not None and atual.version == versao:
        return atual
    linhas = session.scalars(select(LexiconTerm).where(LexiconTerm.active.is_(True))).all()
    lex = compile_lexicon(linhas, version=versao) if linhas else static_lexicon()
    with _lock:
        _cache = lex
    set_vocabulary(lex.vocab)
    return lex


def bump_lexicon_version(session: Session) -> int:
    """Sobe a versão do léxico e devolve a nova (sem commit; quem chama decide)."""
    nova = session.execute(
        text(
            "INSERT INTO settings (key, value) VALUES (:k, to_jsonb(1)) "
            "ON CONFLICT (key) DO UPDATE SET value = "
            "to_jsonb(COALESCE((settings.value #>> '{}')::int, 0) + 1) "
            "RETURNING (value #>> '{}')::int"
        ),
        {"k": VERSION_KEY},
    ).scalar_one()
    return int(nova)
