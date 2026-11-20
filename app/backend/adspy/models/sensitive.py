"""Nichos sensíveis (plano v5, migração 0006): léxico, sugestões, classificação e mercados.

- `lexicon_terms`: o léxico único (nicho, formato, gancho, oferta, público, risco e funil) em
  vários idiomas. Os filtros antigos de nicho adulto e black de saúde também leem dele.
- `lexicon_suggestions`: termos que a mineração, as correções do usuário ou os produtos
  sugerem; só viram termo depois de aceitos.
- `creative_sensitive`: resultado da classificação de um criativo (1:1, só para quem pontuou).
- `concept_markets`: em que países cada conceito (ex.: `sal_azul`) aparece e desde quando.
"""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import (
    REAL,
    BigInteger,
    Boolean,
    Date,
    ForeignKey,
    Index,
    Integer,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from adspy.models.base import (
    EMPTY_JSONB,
    EMPTY_TEXT_ARRAY,
    FALSE,
    NOW,
    TEXT_ARRAY,
    TRUE,
    TSTZ,
    ZERO,
    Base,
    pk_col,
)

EMPTY_JSONB_LIST = text("'[]'::jsonb")


class LexiconTerm(Base):
    """Uma expressão do léxico num idioma.

    `term` é o texto normalizado (sem acento, minúsculo, disfarces desfeitos) e `display` é como
    foi escrito. O mesmo termo em dois nichos vira duas linhas. `concept` liga o mesmo produto ou
    truque entre idiomas (ex.: `sal_azul`). `source='usuario'` e linhas desativadas nunca são
    sobrescritas pela carga da semente.
    """

    __tablename__ = "lexicon_terms"
    __table_args__ = (
        Index("ix_lexicon_terms_niche_key", "niche", "key"),
        Index("ix_lexicon_terms_concept", "concept"),
        Index("ix_lexicon_terms_active", "active"),
    )

    id: Mapped[int] = pk_col()
    concept: Mapped[str | None] = mapped_column(Text)
    # nicho | formato | gancho | oferta | publico | risco | funil
    dimension: Mapped[str] = mapped_column(Text, nullable=False)
    niche: Mapped[str | None] = mapped_column(Text)  # nulo nas dimensões gerais
    key: Mapped[str | None] = mapped_column(Text)  # subnicho ou chave da dimensão
    lang: Mapped[str] = mapped_column(Text, nullable=False)  # pt | es | en | it | fr | de | *
    term: Mapped[str] = mapped_column(Text, nullable=False)
    display: Mapped[str] = mapped_column(Text, nullable=False)
    # forte | medio | baixo | remedio | truque | produto | ingrediente | negativo | emoji
    kind: Mapped[str] = mapped_column(Text, nullable=False)
    weight: Mapped[float] = mapped_column(REAL, nullable=False)
    is_prefix: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=FALSE)
    short_guard: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=FALSE)
    collect: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=FALSE)
    exact_phrase: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=FALSE)
    verified: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=TRUE)
    # semente | minerado | usuario | coleta
    source: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'semente'"))
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=TRUE)
    hits_7d: Mapped[int] = mapped_column(Integer, nullable=False, server_default=ZERO)
    last_hit_at: Mapped[datetime | None] = mapped_column(TSTZ)
    created_at: Mapped[datetime] = mapped_column(TSTZ, nullable=False, server_default=NOW)
    updated_at: Mapped[datetime] = mapped_column(TSTZ, nullable=False, server_default=NOW)


# único por expressão: (dimensão, nicho ou vazio, idioma, termo, tipo)
Index(
    "ux_lexicon_terms_expr",
    LexiconTerm.dimension,
    func.coalesce(LexiconTerm.niche, text("''")),
    LexiconTerm.lang,
    LexiconTerm.term,
    LexiconTerm.kind,
    unique=True,
)


class LexiconSuggestion(Base):
    """Termo sugerido (mineração, correção do usuário ou nome de produto), à espera de decisão."""

    __tablename__ = "lexicon_suggestions"
    __table_args__ = (
        UniqueConstraint("term", "lang", "kind_guess", name="ux_lexicon_suggestions_term"),
        Index("ix_lexicon_suggestions_status", "status"),
    )

    id: Mapped[int] = pk_col()
    term: Mapped[str] = mapped_column(Text, nullable=False)
    display: Mapped[str | None] = mapped_column(Text)
    lang: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'*'"))
    niche_guess: Mapped[str | None] = mapped_column(Text)
    key_guess: Mapped[str | None] = mapped_column(Text)
    # não nulo para o único (term, lang, kind_guess) valer no ON CONFLICT
    kind_guess: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'medio'"))
    support: Mapped[int] = mapped_column(Integer, nullable=False, server_default=ZERO)
    pages: Mapped[int] = mapped_column(Integer, nullable=False, server_default=ZERO)
    lift: Mapped[float | None] = mapped_column(REAL)
    countries: Mapped[list[str]] = mapped_column(
        TEXT_ARRAY, nullable=False, server_default=EMPTY_TEXT_ARRAY
    )
    examples: Mapped[list[int]] = mapped_column(
        ARRAY(BigInteger), nullable=False, server_default=text("'{}'::bigint[]")
    )
    origin: Mapped[str] = mapped_column(Text, nullable=False)  # mineracao | feedback | produto
    # pendente | aceita | recusada
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'pendente'"))
    created_at: Mapped[datetime] = mapped_column(TSTZ, nullable=False, server_default=NOW)
    decided_at: Mapped[datetime | None] = mapped_column(TSTZ)


_ARRAYS_SENSIVEIS = (
    "niches", "subniches", "formats", "ingredients", "concepts", "hooks", "offer_flags",
    "audience", "risk_flags",
)


class CreativeSensitive(Base):
    """Classificação de nicho sensível de um criativo (só existe para quem pontuou).

    `matched` guarda os acertos (termo, campo e peso) para o "por que caiu aqui". `method` diz se
    veio da regra, da IA ou do usuário; `lexicon_version` marca com qual léxico foi feita.
    """

    __tablename__ = "creative_sensitive"
    __table_args__ = (
        *(
            Index(f"ix_cs_{coluna}", coluna, postgresql_using="gin")
            for coluna in _ARRAYS_SENSIVEIS
        ),
        Index("ix_cs_primary_niche", "primary_niche"),
        Index("ix_cs_funnel_type", "funnel_type"),
        Index("ix_cs_status", "status"),
        Index("ix_cs_score", text("score DESC")),
    )

    creative_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("creatives.id", ondelete="CASCADE"), primary_key=True
    )
    niches: Mapped[list[str]] = mapped_column(
        TEXT_ARRAY, nullable=False, server_default=EMPTY_TEXT_ARRAY
    )
    subniches: Mapped[list[str]] = mapped_column(
        TEXT_ARRAY, nullable=False, server_default=EMPTY_TEXT_ARRAY
    )
    primary_niche: Mapped[str | None] = mapped_column(Text)
    primary_subniche: Mapped[str | None] = mapped_column(Text)
    score: Mapped[float] = mapped_column(REAL, nullable=False, server_default=ZERO)
    scores: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default=EMPTY_JSONB)
    # sensivel | duvidoso | fora
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'fora'"))
    funnel_type: Mapped[str | None] = mapped_column(Text)
    formats: Mapped[list[str]] = mapped_column(
        TEXT_ARRAY, nullable=False, server_default=EMPTY_TEXT_ARRAY
    )
    ingredients: Mapped[list[str]] = mapped_column(
        TEXT_ARRAY, nullable=False, server_default=EMPTY_TEXT_ARRAY
    )
    concepts: Mapped[list[str]] = mapped_column(
        TEXT_ARRAY, nullable=False, server_default=EMPTY_TEXT_ARRAY
    )
    hooks: Mapped[list[str]] = mapped_column(
        TEXT_ARRAY, nullable=False, server_default=EMPTY_TEXT_ARRAY
    )
    offer_flags: Mapped[list[str]] = mapped_column(
        TEXT_ARRAY, nullable=False, server_default=EMPTY_TEXT_ARRAY
    )
    audience: Mapped[list[str]] = mapped_column(
        TEXT_ARRAY, nullable=False, server_default=EMPTY_TEXT_ARRAY
    )
    risk_flags: Mapped[list[str]] = mapped_column(
        TEXT_ARRAY, nullable=False, server_default=EMPTY_TEXT_ARRAY
    )
    reg_risk: Mapped[str | None] = mapped_column(Text)  # baixo | medio | alto
    do_not_model: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=FALSE)
    obfuscated: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=FALSE)
    matched: Mapped[list] = mapped_column(JSONB, nullable=False, server_default=EMPTY_JSONB_LIST)
    # regra | ia | manual
    method: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'regra'"))
    lexicon_version: Mapped[int] = mapped_column(Integer, nullable=False, server_default=ZERO)
    ocr_text: Mapped[str | None] = mapped_column(Text)
    ocr_at: Mapped[datetime | None] = mapped_column(TSTZ)
    user_verdict: Mapped[str | None] = mapped_column(Text)  # certo | nicho_errado | nao_sensivel
    classified_at: Mapped[datetime] = mapped_column(TSTZ, nullable=False, server_default=NOW)


class ConceptMarket(Base):
    """Presença de um conceito (produto ou truque) num país: anúncios, criativos e páginas."""

    __tablename__ = "concept_markets"
    __table_args__ = (
        UniqueConstraint("concept", "country", name="ux_concept_markets"),
        Index("ix_concept_markets_niche", "niche"),
    )

    id: Mapped[int] = pk_col()
    concept: Mapped[str] = mapped_column(Text, nullable=False)
    niche: Mapped[str | None] = mapped_column(Text)
    country: Mapped[str] = mapped_column(Text, nullable=False)
    ads_active: Mapped[int] = mapped_column(Integer, nullable=False, server_default=ZERO)
    creatives: Mapped[int] = mapped_column(Integer, nullable=False, server_default=ZERO)
    pages: Mapped[int] = mapped_column(Integer, nullable=False, server_default=ZERO)
    first_seen: Mapped[date | None] = mapped_column(Date)
    last_seen: Mapped[date | None] = mapped_column(Date)
    updated_at: Mapped[datetime] = mapped_column(TSTZ, nullable=False, server_default=NOW)
