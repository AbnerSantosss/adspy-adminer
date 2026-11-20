"""Léxico da semente em memória, sem banco (plano v5, N0).

Serve aos caminhos que não podem abrir sessão (filtros da API, taxonomia, normalizador): todos
leem a transcrição do dicionário em `adspy.seeds.lexicon_sensitive`. A versão editável fica no
banco (`lexicon_terms`) e é lida por `adspy.lexicon.store`.

- `static_rows()` / `static_lexicon()`: as linhas da semente e o léxico compilado (em cache);
- `subject_terms(spec)`: termos de LIKE de um assunto dos filtros antigos (`ADULT_NICHES`,
  `HEALTH_NICHES`, `NICHES`): os termos antigos mais os do léxico ligados por `spec["lexicon"]`;
- `category_terms()`: termos fortes e médios do léxico para as categorias da taxonomia.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Iterable, Mapping
from functools import lru_cache
from typing import Any

from adspy.lexicon.match import Lexicon, compile_lexicon

# Termos do léxico que não entram nos filtros por trecho de texto nem na taxonomia: palavra
# comum demais fora do nicho (ingressos, cartilagem de frango, sal rosa de cozinha...) ou que
# aparece dentro de outra palavra ("cialis" em "especialista", "chule" em "chuleta").
EXCLUDED_TERMS: frozenset[str] = frozenset(
    {
        # palavra solta que é outra coisa
        "cialis", "entradas", "granos", "moles", "lunares", "piles", "rollitos", "llantitas",
        "lonjas", "reductor", "reductora", "stress", "estresse", "estres", "gases", "gas",
        "lombar", "membro", "size", "crown", "coroa", "worms", "vermes", "cartilagem",
        "cartilage", "orgasmo", "cravos", "espinhas", "pochete", "culote", "sugador", "chule",
        "vasinhos", "calores", "kg em",
        # medidos no banco real: "Cataratas do Iguaçu" (passeio) e nervosismo de falar em público
        "cataratas", "nervosismo",
        # frase comum fora do nicho
        "terminar rapido", "termina rapido", "terminou rapido", "termino rapido",
        "durar mas", "last longer", "fios finos", "fios novos",
        "luz vermelha", "luz roja", "oleo de alecrim", "aceite de romero", "rosemary oil",
        "rice water", "hair shedding", "pins and needles", "sal rosa", "receita japonesa",
        "receta japonesa", "cha de hibisco", "cha de canela", "banana com canela",
        "desafio de 21 dias", "desafio de 30 dias", "ritual matinal", "morning ritual",
        "vinagre de manzana", "apple cider vinegar", "oxido nitrico", "nitric oxide",
        "fluxo sanguineo", "flujo sanguineo", "blood flow", "red light therapy", "derma roller",
        "corpo dos sonhos", "homem de verdade", "rock hard", "morning wood", "satisfy her",
        "tratamento capilar", "tratamiento capilar",
    }
)

# Ligação das categorias da taxonomia com o léxico: categoria -> {nicho: subnichos (None =
# todos)}. `pele` fica de fora (a categoria de beleza é mais larga que o nicho).
CATEGORY_LEXICON: dict[str, dict[str, tuple[str, ...] | None]] = {
    "desempenho_masculino": {"desempenho_masculino": None, "prostata": None},
    "calvicie": {
        "calvicie": ("calvicie_masculina", "queda_feminina", "transplante_protese", "barba"),
    },
    "emagrecimento": {"emagrecimento": None},
    "diabetes_glicemia": {"diabetes_glicemia": None},
    "saude_dor_articular": {"dor_articulacoes": None, "neuropatia": None},
    "visao_audicao": {"visao": None, "audicao_zumbido": None},
    "sono_ansiedade": {"sono_ansiedade": None},
}

_STRONG_KINDS = ("forte", "remedio", "produto")
_MEDIUM_KINDS = ("medio", "truque")


def static_rows() -> list[dict[str, Any]]:
    """Linhas da semente (cópias)."""
    from adspy.seeds.lexicon_sensitive import seed_rows

    return seed_rows()


@lru_cache(maxsize=1)
def static_lexicon() -> Lexicon:
    """Léxico compilado da semente (versão 0)."""
    return compile_lexicon(static_rows(), version=0)


def _strip_accents(s: str) -> str:
    d = unicodedata.normalize("NFKD", s)
    return "".join(c for c in d if not unicodedata.combining(c))


def _freeze(mapa: Mapping[str, Iterable[str] | None]) -> tuple[tuple[str, Any], ...]:
    return tuple(
        sorted((n, tuple(k) if k is not None else None) for n, k in mapa.items())
    )


def _selected(
    rows: Iterable[dict[str, Any]], mapa: tuple[tuple[str, Any], ...]
) -> list[dict[str, Any]]:
    alvo = dict(mapa)
    out = []
    for r in rows:
        if r.get("dimension") != "nicho" or r.get("active") is False:
            continue
        niche = r.get("niche")
        if niche not in alvo:
            continue
        keys = alvo[niche]
        if keys is not None and r.get("key") not in keys:
            continue
        if r.get("short_guard") or r.get("term") in EXCLUDED_TERMS:
            continue
        out.append(r)
    return out


@lru_cache(maxsize=256)
def _like_terms(mapa: tuple[tuple[str, Any], ...]) -> tuple[str, ...]:
    """Trechos de LIKE (minúsculos, com e sem acento) dos termos fortes, remédios e truques de
    duas palavras ou mais dos nichos ligados. Fora: termo com menos de 5 letras e termo que
    começa ou termina em palavra de até 2 letras (o LIKE não tem limite de palavra: "ed pills"
    casaria "need pills")."""
    out: list[str] = []
    for r in _selected(static_rows(), mapa):
        kind = r["kind"]
        words = r["term"].split()
        if kind not in ("forte", "remedio") and not (kind == "truque" and len(words) >= 2):
            continue
        if len(words[0]) <= 2 or len(words[-1]) <= 2:
            continue
        shown = (r.get("display") or r["term"]).strip().lower()
        for t in (shown, _strip_accents(shown)):
            if len(t) >= 5:
                out.append(t)
    return tuple(dict.fromkeys(out))


def subject_terms(spec: Mapping[str, Any]) -> list[str]:
    """Termos de um assunto dos filtros antigos: os de `spec["terms"]` mais os do léxico ligados
    por `spec["lexicon"]` ({nicho: [subnichos] ou None}), sem repetir."""
    base = list(spec.get("terms", []))
    mapa = spec.get("lexicon")
    if not mapa:
        return base
    return list(dict.fromkeys([*base, *_like_terms(_freeze(mapa))]))


@lru_cache(maxsize=1)
def category_terms() -> dict[str, dict[str, list[str]]]:
    """Termos do léxico por categoria da taxonomia: `strong` (forte, remédio e produto conferido)
    e `medium` (médio e truque de duas palavras ou mais). Ficam de fora baixo, ingrediente,
    emoji, negativo, termo curto com guarda, produto em mais de um nicho e `EXCLUDED_TERMS`.
    Termo de prefixo leva `*` no fim, como na taxonomia."""
    rows = [r for r in static_rows() if r.get("dimension") == "nicho"]
    niches_of: dict[str, set[str]] = {}
    for r in rows:
        if r["kind"] == "produto":
            niches_of.setdefault(r["term"], set()).add(r["niche"])
    out: dict[str, dict[str, list[str]]] = {}
    for categoria, mapa in CATEGORY_LEXICON.items():
        strong: list[str] = []
        medium: list[str] = []
        for r in _selected(rows, _freeze(mapa)):
            kind = r["kind"]
            words = r["term"].split()
            termo = r["term"] + ("*" if r.get("is_prefix") else "")
            if kind in _STRONG_KINDS:
                if kind == "produto" and (
                    not r.get("verified", True) or len(niches_of.get(r["term"], ())) > 1
                ):
                    continue
                strong.append(termo)
            elif kind in _MEDIUM_KINDS and len(words) >= 2:
                medium.append(termo)
        out[categoria] = {
            "strong": list(dict.fromkeys(strong)),
            "medium": [t for t in dict.fromkeys(medium) if t not in strong],
        }
    return out


def with_lexicon(categoria: str, spec: dict) -> dict:
    """Cópia da especificação da categoria com os termos do léxico somados (sem mexer no
    original). Categoria sem ligação volta igual.

    Termo de uma palavra que um prefixo da própria categoria já pega, com peso igual ou maior,
    não entra ("emagrecer" com "emagrec*" forte): o acerto continua com o termo original."""
    extra = category_terms().get(categoria)
    if not extra:
        return spec

    def base(termo: str) -> str:
        return _strip_accents(termo.rstrip("*")).lower().strip()

    fortes = [base(t) for t in spec.get("strong", []) if t.endswith("*")]
    todos = fortes + [base(t) for t in spec.get("medium", []) if t.endswith("*")]

    def novos(termos: list[str], prefixos: list[str]) -> list[str]:
        return [
            t
            for t in termos
            if " " in base(t) or not any(p and base(t).startswith(p) for p in prefixos)
        ]

    return {
        **spec,
        "strong": [*spec.get("strong", []), *novos(extra["strong"], fortes)],
        "medium": [*spec.get("medium", []), *novos(extra["medium"], todos)],
    }
