"""Casamento de texto normalizado com o léxico (plano v5, §2.3).

`compile_lexicon(linhas)` monta índices em memória (primeira palavra exata e radicais de
prefixo); `match_terms(texto_normalizado, léxico, ...)` devolve os acertos (`Hit`), já com a
guarda de termos curtos e sem repetir o mesmo termo em vários idiomas.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any

from adspy.lexicon.normalize import (
    Vocabulary,
    _deobfuscate,
    build_vocabulary,
    normalize_plain,
    normalize_term,
)

_FIELDS = (
    "id", "concept", "dimension", "niche", "key", "lang", "term", "display", "kind", "weight",
    "is_prefix", "short_guard", "collect", "exact_phrase", "verified", "source", "active",
)


@dataclass(frozen=True, slots=True)
class Hit:
    """Um termo do léxico encontrado num campo do criativo."""

    term_id: int | None
    concept: str | None
    dimension: str
    niche: str | None
    key: str | None
    kind: str
    weight: float
    field: str
    via_deobfuscation: bool = False
    term: str = ""
    display: str = ""
    lang: str = "*"
    # palavra do campo em que o termo aparece pela primeira vez (-1 = não informado)
    pos: int = -1


@dataclass(frozen=True, slots=True)
class _Entry:
    idx: int
    term_id: int | None
    concept: str | None
    dimension: str
    niche: str | None
    key: str | None
    kind: str
    weight: float
    lang: str
    term: str
    display: str
    words: tuple[str, ...]
    is_prefix: bool
    short_guard: bool


@dataclass(eq=False)
class Lexicon:
    """Léxico compilado: entradas, vocabulário e índices de busca."""

    version: int
    entries: tuple[_Entry, ...]
    vocab: Vocabulary
    by_first: dict[str, tuple[int, ...]]
    by_prefix: dict[int, dict[str, tuple[int, ...]]]
    prefix_lens: tuple[int, ...]
    rows: tuple[dict[str, Any], ...] = field(default_factory=tuple)

    def terms_for(
        self,
        niche: str,
        keys: Iterable[str] | None = None,
        kinds: Iterable[str] | None = None,
    ) -> list[dict[str, Any]]:
        """Linhas ativas da dimensão nicho de um nicho (opcional: só as chaves e tipos dados)."""
        keyset = set(keys) if keys is not None else None
        kindset = set(kinds) if kinds is not None else None
        return [
            r
            for r in self.rows
            if r.get("dimension") == "nicho"
            and r.get("niche") == niche
            and (keyset is None or r.get("key") in keyset)
            and (kindset is None or r.get("kind") in kindset)
        ]


def _as_dict(row: Any) -> dict[str, Any]:
    if isinstance(row, Mapping):
        return dict(row)
    return {f: getattr(row, f, None) for f in _FIELDS}


def compile_lexicon(rows: Iterable[Any], version: int = 0) -> Lexicon:
    """Compila linhas do léxico (dicts ou LexiconTerm). Linhas inativas ficam de fora."""
    dict_rows: list[dict[str, Any]] = []
    entries: list[_Entry] = []
    by_first: dict[str, list[int]] = {}
    by_prefix: dict[int, dict[str, list[int]]] = {}
    for raw in rows:
        d = _as_dict(raw)
        if d.get("active") is False:
            continue
        term = d.get("term") or normalize_term(d.get("display"))
        if not term:
            continue
        d["term"] = term
        d.setdefault("display", term)
        dict_rows.append(d)
        words = tuple(term.split())
        is_prefix = bool(d.get("is_prefix"))
        idx = len(entries)
        entries.append(
            _Entry(
                idx=idx,
                term_id=d.get("id"),
                concept=d.get("concept"),
                dimension=d.get("dimension") or "nicho",
                niche=d.get("niche"),
                key=d.get("key"),
                kind=d.get("kind") or "medio",
                weight=float(d.get("weight") if d.get("weight") is not None else 0.6),
                lang=d.get("lang") or "*",
                term=term,
                display=d.get("display") or term,
                words=words,
                is_prefix=is_prefix,
                short_guard=bool(d.get("short_guard")),
            )
        )
        if is_prefix and len(words) == 1:
            by_prefix.setdefault(len(words[0]), {}).setdefault(words[0], []).append(idx)
        else:
            by_first.setdefault(words[0], []).append(idx)
    return Lexicon(
        version=version,
        entries=tuple(entries),
        vocab=build_vocabulary(dict_rows),
        by_first={k: tuple(v) for k, v in by_first.items()},
        by_prefix={
            size: {k: tuple(v) for k, v in stems.items()}
            for size, stems in sorted(by_prefix.items())
        },
        prefix_lens=tuple(sorted(by_prefix)),
        rows=tuple(dict_rows),
    )


def _matches_at(e: _Entry, words: list[str], i: int, n: int) -> bool:
    k = len(e.words)
    if k == 1:
        return True
    if i + k > n:
        return False
    for j in range(1, k - 1):
        if words[i + j] != e.words[j]:
            return False
    last = words[i + k - 1]
    return last.startswith(e.words[-1]) if e.is_prefix else last == e.words[-1]


def _scan(
    words: list[str], lexicon: Lexicon
) -> tuple[list[int], dict[int, list[tuple[int, int]]]]:
    """Entradas que aparecem no texto (na ordem do primeiro acerto, sem repetir) e os trechos
    de palavras (início, fim) de cada ocorrência."""
    found: list[int] = []
    spans: dict[int, list[tuple[int, int]]] = {}
    entries = lexicon.entries
    by_first = lexicon.by_first
    by_prefix = lexicon.by_prefix
    plens = lexicon.prefix_lens
    n = len(words)
    for i, w in enumerate(words):
        cands = by_first.get(w)
        if cands:
            for idx in cands:
                e = entries[idx]
                if _matches_at(e, words, i, n):
                    lst = spans.get(idx)
                    if lst is None:
                        spans[idx] = [(i, i + len(e.words))]
                        found.append(idx)
                    else:
                        lst.append((i, i + len(e.words)))
        for size in plens:
            if len(w) < size:
                break
            stems = by_prefix[size].get(w[:size])
            if stems:
                for idx in stems:
                    lst = spans.get(idx)
                    if lst is None:
                        spans[idx] = [(i, i + 1)]
                        found.append(idx)
                    else:
                        lst.append((i, i + 1))
    return found, spans


def _covered(
    idx: int,
    entries: tuple[_Entry, ...],
    spans: dict[int, list[tuple[int, int]]],
    niche_spans: list[tuple[int, int, int]],
) -> bool:
    """Termo de nicho que só aparece dentro de outro termo de nicho maior ("mounjaro" dentro de
    "mounjaro natural", "truque do sal" dentro de "truque do sal rosa", "vibrador" dentro do
    negativo "vibrador de concreto"); o radical de prefixo também cede à palavra exata no mesmo
    lugar ("emagrec*" e "emagrecer")."""
    e = entries[idx]
    for s, t in spans[idx]:
        coberto = False
        for s2, t2, j in niche_spans:
            if j == idx or s2 > s or t > t2:
                continue
            if t2 - s2 > t - s or (
                e.is_prefix and not entries[j].is_prefix and entries[j].niche == e.niche
            ):
                coberto = True
                break
        if not coberto:
            return False
    return True


@lru_cache(maxsize=4096)
def _guard_re(display: str) -> re.Pattern[str]:
    core = display.strip(" .,;:!?¡¿'\"()[]{}-")
    alts = [re.escape(core.upper())]
    if core != core.lower() and core != core.upper():
        alts.append(re.escape(core))
    return re.compile(r"(?<!\w)(?:" + "|".join(alts) + r")(?!\w)")


def _guard_ok(e: _Entry, lang: str | None, original: str | None) -> bool:
    """Termo curto (ED, CBD, Band…): idioma igual passa; idioma diferente falha; sem idioma,
    exige a palavra em maiúsculas (ou escrita como no léxico) no texto original."""
    if lang and lang != "*" and e.lang != "*" and lang != e.lang:
        return False
    if lang and lang == e.lang:
        return True
    if not original:
        return False
    return _guard_re(e.display).search(original) is not None


def _negative_ok(e: _Entry, lang: str | None) -> bool:
    """Negativo só vale no próprio idioma quando o idioma do texto é conhecido (N1b): o "auto"
    (carro) do espanhol não pode derrubar o "auto-renews" de um anúncio em inglês. Termo
    positivo continua valendo em qualquer idioma (português e espanhol se misturam)."""
    return e.kind != "negativo" or not lang or lang == "*" or e.lang in ("*", lang)


def _rank(e: _Entry, lang: str | None) -> tuple[int, float]:
    return (2 if lang and e.lang == lang else 1 if e.lang == "*" else 0, e.weight)


def match_terms(
    text_norm: str,
    lexicon: Lexicon,
    *,
    lang: str | None = None,
    field: str = "ad",
    original: str | None = None,
    plain: str | None = None,
) -> list[Hit]:
    """Acertos do léxico num texto já normalizado (saída de `deobfuscate`).

    - `lang`: idioma do texto, se conhecido (vale para a guarda de termos curtos e para escolher
      entre o mesmo termo em vários idiomas);
    - `original`: o texto como veio (para a guarda de termos curtos);
    - `plain`: `normalize_plain(original)`; quando dado, marca `via_deobfuscation` nos acertos
      que só existem por causa dos disfarces.
    """
    words = text_norm.split()
    if not words:
        return []
    idxs, spans = _scan(words, lexicon)
    if not idxs:
        return []
    entries = lexicon.entries
    plain_set: set[int] | None = None
    if plain is not None and plain != text_norm:
        plain_set = set(_scan(plain.split(), lexicon)[0])
    ok = [
        i
        for i in idxs
        if (not entries[i].short_guard or _guard_ok(entries[i], lang, original))
        and _negative_ok(entries[i], lang)
    ]
    niche_spans = [
        (s, t, i) for i in ok if entries[i].dimension == "nicho" for s, t in spans[i]
    ]
    best: dict[tuple[Any, ...], _Entry] = {}
    for idx in ok:
        e = entries[idx]
        if e.dimension == "nicho" and len(niche_spans) > 1 and _covered(
            idx, entries, spans, niche_spans
        ):
            continue
        k = (e.dimension, e.niche, e.term, e.kind)
        cur = best.get(k)
        if cur is None or _rank(e, lang) > _rank(cur, lang):
            best[k] = e
    return [
        Hit(
            term_id=e.term_id,
            concept=e.concept,
            dimension=e.dimension,
            niche=e.niche,
            key=e.key,
            kind=e.kind,
            weight=e.weight,
            field=field,
            via_deobfuscation=plain_set is not None and e.idx not in plain_set,
            term=e.term,
            display=e.display,
            lang=e.lang,
            pos=spans[e.idx][0][0],
        )
        for e in best.values()
    ]


def match_text(
    text: str | None,
    lexicon: Lexicon,
    *,
    lang: str | None = None,
    field: str = "ad",
) -> tuple[list[Hit], bool]:
    """Normaliza (desfazendo disfarces) e casa: (acertos, tinha disfarce em palavra de nicho?)."""
    norm, obf, changed = _deobfuscate(text, lexicon.vocab)
    plain = normalize_plain(text) if changed else None
    hits = match_terms(norm, lexicon, lang=lang, field=field, original=text, plain=plain)
    return hits, obf
