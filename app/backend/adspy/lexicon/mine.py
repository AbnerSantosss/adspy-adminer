"""Mineração de termos para o léxico de nichos sensíveis (plano v5, §2.3, N4).

Funções puras (não tocam no banco):

- `suggest_terms(sens_docs, background_docs, lexicon, *, lang, ...)`: n-gramas de 1 a 4
  palavras que aparecem muito mais nos anúncios sensíveis do que no fundo (anúncios não
  sensíveis do mesmo idioma) e que o léxico ainda não pega. Ficam os que estão em pelo menos
  `min_support` criativos de pelo menos `min_pages` páginas, com lift ≥ `min_lift` (palavra
  solta: lift ≥ `min_word_lift`, porque palavra genérica sobra fácil). A nota é
  páginas × log2(1 + lift) × (0,5 + 0,5 × pureza), em que pureza é a fração dos criativos no
  nicho mais comum; palavra solta espalhada por vários nichos (pureza < 0,5) sai como `baixo`.
  Também procura candidatos a produto: palavra com inicial maiúscula repetida nos títulos (do
  anúncio e do `<title>` da página de venda) de 2 ou mais anunciantes e escrita com maiúscula
  no meio da frase (nome próprio).
- `feedback_suggestions(rows, lexicon, ...)`: sugestões que nascem das correções do usuário
  (`creative_sensitive.user_verdict`, linhas `method='manual'`). O termo que causou um acerto
  errado vira sugestão de negativo (o termo com as palavras em volta, como "vibrador de
  concreto") e, se errou em 2 ou mais criativos, de rebaixamento (tipo `baixo`); o anúncio que o
  usuário marcou como sensível e que a regra sozinha não põe no nicho vira sugestão de termo
  novo (os n-gramas dele mais raros no fundo).

O texto passa pelo anti-disfarce (`normalize.deobfuscate`) antes de virar n-grama. Ficam de
fora: o que o léxico já pega (`match_terms` com qualquer acerto), a palavra solta que já está
dentro de um termo de 2 ou mais palavras ("hair" de "hair loss"; só volta se sair como
`forte`, como "hiperplasia"), palavras vazias e de
narrativa ("disse", "tried", "years ago"), nomes de marca e de plataforma, número solto, campo
de catálogo (`{{product.brand}}`) e nomes de página (o n-grama que é o nome da maioria das
páginas que o usam é marca do anunciante).

Quem grava em `lexicon_suggestions` é `mine_tasks.mine_lexicon`.
"""

from __future__ import annotations

import math
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any

from adspy.lexicon.classify import SENSIVEL, classify_hits
from adspy.lexicon.match import Hit, Lexicon, match_terms
from adspy.lexicon.normalize import STOPWORDS, Vocabulary, deobfuscate, normalize_plain
from adspy.lexicon.normalize import normalize_term as _normalize_term

MAX_N = 4  # n-gramas de 1 a 4 palavras
MAX_CHARS = 4000  # texto por documento (o resto quase nunca muda a contagem)
MAX_EXAMPLES = 5
MAX_COUNTRIES = 12
MAX_SUGGESTIONS = 300  # teto de sugestões de uma chamada de `suggest_terms`

WORD_MIN_LIFT = 8.0  # palavra solta precisa de lift maior que a expressão
LOW_PURITY = 0.5  # palavra solta com menos da metade dos criativos num nicho: tipo `baixo`
STRONG_LIFT = 20.0  # tipo sugerido `forte`: lift alto, quase sempre o mesmo nicho, 3+ páginas
STRONG_PURITY = 0.9
STRONG_PAGES = 3
SUBSUME_RATIO = 0.8  # o n-grama maior engole o menor quando cobre 80% dos criativos dele
PAGE_NAME_SHARE = 0.6  # n-grama no nome de 60% das páginas que o usam = marca do anunciante
PRODUCT_CAPS_SHARE = 0.7  # produto: maiúscula em 70% das vezes no meio da frase
PRODUCT_MIN_MID = 2  # ... com pelo menos 2 ocorrências no meio da frase

MINERACAO = "mineracao"
FEEDBACK = "feedback"
PRODUTO = "produto"

VERDICT_OK = "certo"
VERDICT_WRONG_NICHE = "nicho_errado"
VERDICT_NOT_SENSITIVE = "nao_sensivel"
_VERDICT_LABEL = {
    VERDICT_OK: "certo",
    VERDICT_WRONG_NICHE: "nicho errado",
    VERDICT_NOT_SENSITIVE: "não é sensível",
}

# tipos que a correção pode rebaixar para `baixo` (negativo, emoji, ingrediente e baixo não)
DEMOTABLE_KINDS = frozenset({"forte", "medio", "truque", "produto", "remedio"})

# Palavras funcionais curtas (o STOPWORDS do normalize só tem palavras de 4+ letras) e pedaços
# de endereço. Não podem ficar na ponta de um n-grama; no meio, podem ("vibrador de concreto").
_FUNCTION_WORDS: frozenset[str] = frozenset(
    """
    a o e de da do das dos em no na nos nas um uma uns umas com sem por que se ao aos as os ou
    mas meu minha meus minhas seu sua teu tua eu tu ele ela eles elas me te lhe lhes nao sim so
    ja ate tem ter ser foi era sao esta estao vai vou pode quer ver veja faz fazer nem num numa
    pra pro pras pros dia mes ano voce ser sua seus suas
    el la los las un una unos unas del al en con sin su sus mi mis tu tus es son fue muy mas ya
    si y lo le les este ese esa eso hay
    the an and or of to in on at by for with is are was were be it its you my our we they he
    she his her not no yes do can will just get got all any out up how why who
    didn doesn don isn wasn weren couldn wouldn shouldn haven hasn hadn won aren ain
    il gli le di da per che non ma mi ti ci vi suo
    des du au aux et ou avec par sur qui ne pas sa son ses mon ma mes ton ta tes est
    der die das den dem des ein und mit fur von zu im am an auf ist sind ich du er sie es wir ihr
    www http https com br net org html php products collections
    """.split()
)

# Palavras comuns de narrativa, depoimento e chamada (verbo, tempo, quantidade). O fundo de
# produto físico quase não conta história, então elas saem com lift alto nos anúncios sensíveis
# ("disse", "tried", "years ago") sem dizer nada do nicho. Mesma regra das funcionais: não ficam
# na ponta do n-grama.
_COMMON_WORDS: frozenset[str] = frozenset(
    """
    estar estou estava estive esteve ficar fica ficou fiquei podem poder podia poderia consegue
    conseguir consegui consigo deixa deixar deixou sabe saber sabia acho achei disse disseram
    falou contou tentei tentou parece parecia sentir sinto senti sente durante enquanto entao
    vezes semanas meses mes dia idade velho velha depois dois duas tres quatro cinco seis sete
    oito nove anos atras finalmente ninguem vamos aqui consulta avaliacao agende agendar agenda
    marque atendimento chame
    ayuda ayudar ayudan durante hacia dijo decia dice habia podia puede pueden pude veces
    sentirte sentir siento senti siente estaba estar estoy tiene tener tengo tenia hace hacer
    hice cuando porque tambien todo toda todos nada siempre nunca despues antes otro otra mismo
    vez anos meses semana semanas dias tiempo cosa cosas gente persona personas asi finalmente
    nadie vamos solo dos tres cuatro cinco seis siete ocho nueve diez cita consulta agenda
    agendar
    feel feeling felt because better tried trying nothing told tell said says again three
    four five seven eight nine going came come coming finally years year months month weeks week
    ago old something everything anything really actually never always still even much many
    other same since until ever back first last next another someone everyone nobody thing
    things people little long know knew think thought want wanted need needed started start
    help helps helped book call stopped worse stood times husband wife morning honestly please
    read kitchen table dinner birthday decades
    """.split()
)

# Marcas e plataformas (de venda, pagamento, rede social e checkout): aparecem em qualquer
# nicho e nunca são termo de nicho.
_BRANDS: frozenset[str] = frozenset(
    """
    shopee amazon mercadolivre hotmart kiwify eduzz monetizze braip shopify whatsapp whats
    zap instagram insta facebook tiktok youtube google meta messenger aliexpress temu shein
    magalu americanas kabum paypal pix visa mastercard clickbank digistore digistore24
    perfectpay ticto yampi cartpanda appmax pagseguro mercadopago stripe linktree nuvemshop
    lojaintegrada wix wordpress telegram kwai pinterest twitter
    """.split()
)
_BRAND_PHRASES: frozenset[str] = frozenset(
    {"mercado livre", "mercado pago", "pague seguro", "loja integrada", "perfect pay"}
)

_WORD_RE = re.compile(r"[a-z0-9]+")
# campo de catálogo do anúncio dinâmico ("{{product.brand}}"): não é texto do anunciante
_PLACEHOLDER_RE = re.compile(r"\{\{[^{}]*\}\}")
_SEG_RE = re.compile(r"[\r\n]+|(?<=[,.!?;:…])\s+|\s+[-–—|•·]+\s+|[\"“”«»()\[\]{}]")
_CAP_WORD = re.compile(
    r"(?<!\w)([A-ZÀ-ÖØ-Þ][a-zà-öø-ÿ]+(?:[A-ZÀ-ÖØ-Þ][a-zà-öø-ÿ]+)*)(?!\w)"
)


# --------------------------------------------------------------------------- formatos de saída


@dataclass(slots=True)
class Suggestion:
    """Uma sugestão de termo (as colunas de `lexicon_suggestions`, mais nota e motivo)."""

    term: str  # normalizado (forma de `lexicon_terms.term`)
    display: str  # como aparece nos anúncios
    lang: str = "*"
    niche_guess: str | None = None
    key_guess: str | None = None
    kind_guess: str = "medio"  # forte | medio | baixo | produto | negativo ...
    support: int = 0  # criativos
    pages: int = 0  # páginas (anunciantes)
    lift: float | None = None  # quantas vezes mais comum nos sensíveis do que no fundo
    countries: list[str] = field(default_factory=list)  # do mais frequente ao menos
    examples: list[int] = field(default_factory=list)  # ids de criativo
    origin: str = MINERACAO  # mineracao | feedback | produto
    score: float = 0.0  # ordenação (páginas × log2(1 + lift))
    reason: str = ""  # frase curta para a tela

    def key(self) -> tuple[str, str, str]:
        """A chave única de `lexicon_suggestions` (termo, idioma, tipo)."""
        return (self.term, self.lang or "*", self.kind_guess)

    def row(self) -> dict[str, Any]:
        """As colunas de `lexicon_suggestions` (sem id, status e datas)."""
        return {
            "term": self.term,
            "display": self.display,
            "lang": self.lang or "*",
            "niche_guess": self.niche_guess,
            "key_guess": self.key_guess,
            "kind_guess": self.kind_guess,
            "support": int(self.support),
            "pages": int(self.pages),
            "lift": self.lift,
            "countries": list(self.countries),
            "examples": [int(x) for x in self.examples],
            "origin": self.origin,
        }

    def as_dict(self) -> dict[str, Any]:
        """Tudo, para relatório ou API."""
        return {**self.row(), "score": round(self.score, 3), "reason": self.reason}


@dataclass(slots=True)
class MineDoc:
    """Um criativo para a mineração."""

    id: int
    text: str  # texto do anunciante: corpo, título, descrição do link e OCR
    page: Any = None  # id da página (anunciante)
    countries: tuple[str, ...] = ()
    niche: str | None = None  # nicho principal (dos sensíveis)
    key: str | None = None  # subnicho principal
    page_name: str | None = None
    titles: tuple[str, ...] = ()  # título do anúncio e `<title>` da página de venda


@dataclass(slots=True)
class FeedbackDoc:
    """Um criativo corrigido pelo usuário (linha manual de `creative_sensitive`)."""

    id: int
    verdict: str  # certo | nicho_errado | nao_sensivel
    status: str | None = None
    primary_niche: str | None = None  # já corrigido pelo usuário
    primary_subniche: str | None = None
    matched: list[dict[str, Any]] = field(default_factory=list)  # o que a regra achou
    fields: dict[str, str | None] = field(default_factory=dict)  # campos do classificador
    page: Any = None
    countries: tuple[str, ...] = ()


def _get(x: Any, name: str, default: Any = None) -> Any:
    if isinstance(x, Mapping):
        return x.get(name, default)
    return getattr(x, name, default)


def _tuple(v: Any) -> tuple[str, ...]:
    if not v:
        return ()
    if isinstance(v, str):
        return (v,)
    return tuple(str(x) for x in v if x)


def as_doc(x: Any) -> MineDoc:
    """Aceita `MineDoc`, dict ou objeto com os mesmos nomes."""
    if isinstance(x, MineDoc):
        return x
    return MineDoc(
        id=int(_get(x, "id")),
        text=str(_get(x, "text") or ""),
        page=_get(x, "page"),
        countries=_tuple(_get(x, "countries")),
        niche=_get(x, "niche"),
        key=_get(x, "key"),
        page_name=_get(x, "page_name"),
        titles=_tuple(_get(x, "titles")),
    )


def as_feedback(x: Any) -> FeedbackDoc:
    """Aceita `FeedbackDoc`, dict ou objeto com os mesmos nomes (`id` ou `creative_id`)."""
    if isinstance(x, FeedbackDoc):
        return x
    ident = _get(x, "id")
    if ident is None:
        ident = _get(x, "creative_id")
    campos = dict(_get(x, "fields") or {})
    if not campos and _get(x, "text"):
        campos = {"ad": _get(x, "text")}
    return FeedbackDoc(
        id=int(ident),
        verdict=str(_get(x, "verdict") or _get(x, "user_verdict") or ""),
        status=_get(x, "status"),
        primary_niche=_get(x, "primary_niche"),
        primary_subniche=_get(x, "primary_subniche"),
        matched=list(_get(x, "matched") or []),
        fields=campos,
        page=_get(x, "page"),
        countries=_tuple(_get(x, "countries")),
    )


# --------------------------------------------------------------------------- texto e n-gramas


@lru_cache(maxsize=200_000)
def _border(w: str) -> bool:
    """Palavra que pode ficar na ponta de um n-grama (de conteúdo, com 3+ letras)."""
    if w in STOPWORDS or w in _FUNCTION_WORDS or w in _COMMON_WORDS:
        return False
    return sum(ch.isalpha() for ch in w) >= 3


@lru_cache(maxsize=200_000)
def _unigram_ok(w: str) -> bool:
    return _border(w) and sum(ch.isalpha() for ch in w) >= 4


def _runs(text: str | None, vocab: Vocabulary) -> list[list[str]]:
    """Trechos de palavras seguidas: a pontuação, o emoji, o `%` e o "50+" quebram o trecho."""
    if not text:
        return []
    runs: list[list[str]] = []
    for seg in _SEG_RE.split(_PLACEHOLDER_RE.sub("\n", text[:MAX_CHARS])):
        if not seg or not seg.strip():
            continue
        norm, _obf = deobfuscate(seg, vocab)
        atual: list[str] = []
        for tok in norm.split():
            if _WORD_RE.fullmatch(tok):
                atual.append(sys.intern(tok))
            elif atual:
                runs.append(atual)
                atual = []
        if atual:
            runs.append(atual)
    return runs


def _ngrams(
    runs: Iterable[Sequence[str]], max_n: int = MAX_N, firsts: set[str] | None = None
) -> set[str]:
    """N-gramas de 1 a `max_n` palavras com as duas pontas de conteúdo (com `firsts`, só os que
    começam por uma dessas palavras: atalho para contar só candidatos no fundo)."""
    out: set[str] = set()
    for ws in runs:
        n_ws = len(ws)
        for i in range(n_ws):
            if firsts is not None and ws[i] not in firsts:
                continue
            if not _border(ws[i]):
                continue
            if _unigram_ok(ws[i]):
                out.add(ws[i])
            for n in range(2, max_n + 1):
                j = i + n - 1
                if j >= n_ws:
                    break
                if _border(ws[j]):
                    out.add(" ".join(ws[i : j + 1]))
    return out


def _is_brand(g: str) -> bool:
    if g in _BRAND_PHRASES:
        return True
    return any(w in _BRANDS for w in g.split()) or any(p in g for p in _BRAND_PHRASES)


def _known(g: str, lexicon: Lexicon, lang: str | None) -> bool:
    """O léxico já pega esse texto (qualquer acerto, de qualquer dimensão e tipo)?"""
    return bool(match_terms(g, lexicon, lang=lang))


def _term_words(lexicon: Lexicon, lang: str | None) -> frozenset[str]:
    """Palavras de dentro dos termos de 2 ou mais palavras do idioma ("hair" e "loss" de "hair
    loss"). A expressão já está no léxico; a palavra sozinha é genérica demais para sugerir."""
    return frozenset(
        w
        for e in lexicon.entries
        if len(e.words) > 1 and (lang is None or e.lang in ("*", lang))
        for w in e.words
    )


def _lift(s: int, ns: int, b: int, nb: int) -> float:
    """(s/ns) / ((b+1)/(nb+1)): suavizado, sem fundo dá no máximo 1 (nada passa)."""
    if ns <= 0:
        return 0.0
    return (s / ns) / ((b + 1) / (nb + 1))


@lru_cache(maxsize=4096)
def _fold_char(ch: str) -> str:
    base = unicodedata.normalize("NFD", ch)[:1] or ch
    return base.lower()[:1] or ch


@lru_cache(maxsize=8192)
def _fold_chars(s: str) -> str:
    """Minúsculo e sem acento, caractere por caractere (o tamanho não muda). Guardado em cache:
    o mesmo texto passa aqui uma vez por candidato."""
    if s.isascii():
        return s.lower()
    return "".join(map(_fold_char, s))


def _gram_re(g: str) -> re.Pattern[str]:
    partes = [re.escape(w) for w in g.split()]
    return re.compile(r"(?<![a-z0-9])" + r"[^a-z0-9]{1,6}".join(partes) + r"(?![a-z0-9])")


def _display(g: str, texts: Iterable[str | None], *, keep_case: bool = False) -> str:
    """Como o n-grama aparece escrito nos textos (com acento); sem achar, o próprio n-grama."""
    pat = _gram_re(g)
    formas: Counter[str] = Counter()
    for t in texts:
        if not t:
            continue
        t = t[:MAX_CHARS]
        for m in pat.finditer(_fold_chars(t)):
            forma = " ".join(t[m.start() : m.end()].split())
            if forma:
                formas[forma] += 1
    if not formas:
        return g
    forma = formas.most_common(1)[0][0]
    return forma if keep_case else forma.lower()


def _countries(docs: Iterable[Any]) -> list[str]:
    cont: Counter[str] = Counter()
    for d in docs:
        for c in d.countries:
            cont[c] += 1
    return [c for c, _n in sorted(cont.items(), key=lambda kv: (-kv[1], kv[0]))][:MAX_COUNTRIES]


def _examples(docs: Sequence[Any], n: int = MAX_EXAMPLES) -> list[int]:
    """Até `n` ids, um por página primeiro."""
    out: list[int] = []
    paginas: set[Any] = set()
    for d in docs:
        if d.page not in paginas:
            paginas.add(d.page)
            out.append(d.id)
            if len(out) >= n:
                return out
    for d in docs:
        if d.id not in out:
            out.append(d.id)
            if len(out) >= n:
                break
    return out


def _page_key(d: MineDoc) -> Any:
    return d.page if d.page is not None else ("doc", d.id)


def _score(pages: int, lift: float, purity: float) -> float:
    """Nota da sugestão: páginas × log2(1 + lift), descontada quando o nicho é incerto."""
    return pages * math.log2(1 + lift) * (0.5 + 0.5 * purity)


def _purity_note(niche: str | None, purity: float) -> str:
    return f"; {round(purity * 100)}% em {niche}" if niche else "; sem nicho"


def _guess(docs: Sequence[MineDoc]) -> tuple[str | None, str | None, float]:
    """(nicho mais comum, subnicho mais comum dentro dele, fração dos criativos no nicho)."""
    nichos = Counter(d.niche for d in docs if d.niche)
    if not nichos:
        return None, None, 0.0
    nicho, n = nichos.most_common(1)[0]
    chaves = Counter(d.key for d in docs if d.niche == nicho and d.key)
    chave = chaves.most_common(1)[0][0] if chaves else None
    return nicho, chave, n / max(1, len(docs))


def _subgrams(ws: Sequence[str]) -> Iterable[str]:
    k = len(ws)
    for n in range(1, k):
        for i in range(k - n + 1):
            yield " ".join(ws[i : i + n])


def _consolidate(
    cands: set[str], support: Mapping[str, int], docs_of: Mapping[str, Sequence[int]]
) -> set[str]:
    """Tira a redundância entre n-gramas que se contêm ou que vêm sempre juntos.

    - "sal azul" e "sal azul original": se o maior está em 80% ou mais dos criativos do menor,
      fica o maior; senão, fica o menor (o maior é só uma variação dele).
    - n-gramas que se sobrepõem e saem exatamente dos mesmos criativos (o mesmo texto repetido)
      viram um só: o mais longo.
    """
    drop: set[str] = set()
    for g in sorted(cands, key=lambda x: (-x.count(" "), x)):
        ws = g.split()
        if len(ws) == 1:
            continue
        for sub in _subgrams(ws):
            if sub not in cands:
                continue
            if support[g] >= SUBSUME_RATIO * support[sub]:
                drop.add(sub)
            else:
                drop.add(g)
    keep = cands - drop
    grupos: dict[frozenset[int], list[str]] = defaultdict(list)
    for g in keep:
        grupos[frozenset(docs_of[g])].append(g)
    for gs in grupos.values():
        if len(gs) < 2:
            continue
        gs.sort(key=lambda x: (-x.count(" "), x))
        ficam: list[set[str]] = []
        for g in gs:
            palavras = set(g.split())
            if any(palavras & f for f in ficam):
                keep.discard(g)
            else:
                ficam.append(palavras)
    return keep


def _page_name_like(g: str, docs: Sequence[MineDoc], names: Mapping[Any, str]) -> bool:
    """O n-grama está no nome da maioria das páginas que o usam (marca do anunciante)?"""
    paginas = {_page_key(d) for d in docs}
    if not paginas:
        return False
    alvo = f" {g} "
    com_nome = sum(1 for p in paginas if alvo in names.get(p, ""))
    return com_nome / len(paginas) >= PAGE_NAME_SHARE


def _page_brand_words(
    docs: Sequence[MineDoc], runs_of: Sequence[list[list[str]]], vocab: Vocabulary
) -> set[str]:
    """Palavras do nome da página que quase só aparecem nos anúncios das páginas com esse nome
    (a marca do anunciante: "vitaflora" de "Vitaflora Naturais"). Uma palavra comum do nome
    ("saúde", "natural") aparece em muitas outras páginas e não entra."""
    nome_de: dict[Any, set[str]] = {}
    for d in docs:
        k = _page_key(d)
        if k not in nome_de:
            nome_de[k] = {w for run in _runs(d.page_name, vocab) for w in run if _unigram_ok(w)}
    todas: set[str] = set().union(*nome_de.values()) if nome_de else set()
    if not todas:
        return set()
    usam: dict[str, set[Any]] = defaultdict(set)
    for d, runs in zip(docs, runs_of, strict=True):
        k = _page_key(d)
        for run in runs:
            for w in run:
                if w in todas:
                    usam[w].add(k)
    return {
        w
        for w, paginas in usam.items()
        if sum(1 for p in paginas if w in nome_de[p]) / len(paginas) >= PAGE_NAME_SHARE
    }


def _mid_sentence_caps(word: str, texts: Iterable[str]) -> tuple[int, int]:
    """(vezes no meio da frase, vezes com maiúscula no meio da frase) de uma palavra."""
    pat = _gram_re(word)
    meio = maiusc = 0
    for t in texts:
        if not t:
            continue
        t = t[:MAX_CHARS]
        for m in pat.finditer(_fold_chars(t)):
            # meio da frase = depois de palavra ou vírgula (emoji, seta e ponto abrem frase)
            i = m.start() - 1
            while i >= 0 and t[i] in " \t":
                i -= 1
            if i < 0 or not (t[i].isalnum() or t[i] == ","):
                continue
            meio += 1
            if t[m.start()].isupper():
                maiusc += 1
    return meio, maiusc


# --------------------------------------------------------------------------- suggest_terms


def suggest_terms(
    sens_docs: Iterable[Any],
    background_docs: Iterable[Any],
    lexicon: Lexicon,
    *,
    lang: str | None,
    min_support: int = 5,
    min_pages: int = 2,
    min_lift: float = 3.0,
    min_word_lift: float = WORD_MIN_LIFT,
    max_n: int = MAX_N,
    limit: int = MAX_SUGGESTIONS,
) -> list[Suggestion]:
    """N-gramas típicos dos anúncios sensíveis que o léxico ainda não pega (ver o topo).

    `sens_docs` e `background_docs` são `MineDoc` (ou dicts com os mesmos nomes) de um mesmo
    idioma `lang`. Devolve as sugestões da maior nota para a menor (no máximo `limit`).
    """
    docs = [as_doc(d) for d in sens_docs]
    if not docs:
        return []
    vocab = lexicon.vocab
    ns = len(docs)

    # 1ª passada nos sensíveis: suporte de cada n-grama e palavras com maiúscula nos títulos
    runs_of: list[list[list[str]]] = []
    support: Counter[str] = Counter()
    for d in docs:
        runs = _runs(d.text, vocab)
        runs_of.append(runs)
        support.update(_ngrams(runs, max_n))
    titulo_paginas: dict[str, set[Any]] = defaultdict(set)
    titulo_formas: dict[str, Counter[str]] = defaultdict(Counter)
    for d in docs:
        for t in d.titles:
            for m in _CAP_WORD.finditer(t or ""):
                forma = m.group(1)
                w = _normalize_term(forma)
                if " " in w or not _unigram_ok(w):
                    continue
                titulo_paginas[w].add(_page_key(d))
                titulo_formas[w][forma] += 1

    cands = {g for g, s in support.items() if s >= min_support}
    prod_cands = {w for w, ps in titulo_paginas.items() if len(ps) >= min_pages}

    # 2ª passada: criativos e páginas de cada candidato
    alvo = cands | prod_cands
    docs_of: dict[str, list[int]] = defaultdict(list)
    for i, (d, runs) in enumerate(zip(docs, runs_of, strict=True)):
        grams = _ngrams(runs, max_n)
        for g in grams & alvo:
            docs_of[g].append(i)
        for t in d.titles:
            for w in _ngrams(_runs(t, vocab), 1) & prod_cands:
                if not docs_of[w] or docs_of[w][-1] != i:
                    docs_of[w].append(i)
    paginas_of = {g: {_page_key(docs[i]) for i in idx} for g, idx in docs_of.items()}
    cands = {g for g in cands if len(paginas_of.get(g, ())) >= min_pages}
    cands = {g for g in cands if not _is_brand(g) and not _known(g, lexicon, lang)}
    prod_cands = {
        w
        for w in prod_cands
        if len(docs_of.get(w, ())) >= min_support
        and not _is_brand(w)
        and not _known(w, lexicon, lang)
    }

    # fundo: só os candidatos
    alvo = cands | prod_cands
    firsts = {g.split(" ", 1)[0] for g in alvo}
    nb = 0
    bg_count: Counter[str] = Counter()
    for raw in background_docs:
        d = as_doc(raw)
        nb += 1
        bg_count.update(_ngrams(_runs(d.text, vocab), max_n, firsts) & alvo)
    lifts = {g: _lift(len(docs_of[g]), ns, bg_count[g], nb) for g in alvo}
    piso_palavra = max(min_lift, min_word_lift)
    cands = {g for g in cands if lifts[g] >= (min_lift if " " in g else piso_palavra)}

    # nome de página (marca do anunciante): o n-grama inteiro no nome, ou uma palavra de marca
    nomes: dict[Any, str] = {}
    for d in docs:
        k = _page_key(d)
        if k not in nomes:
            nomes[k] = f" {normalize_plain(d.page_name)} " if d.page_name else ""
    marcas = _page_brand_words(docs, runs_of, vocab)
    cands = {
        g
        for g in cands
        if not marcas.intersection(g.split())
        and not _page_name_like(g, [docs[i] for i in docs_of[g]], nomes)
    }

    # produto: nome próprio (maiúscula no meio da frase), lift bom, fora do léxico
    produtos: list[Suggestion] = []
    for w in sorted(prod_cands):
        if lifts[w] < min_lift:
            continue
        sup = [docs[i] for i in docs_of[w]]
        textos = [d.text for d in sup]
        meio, maiusc = _mid_sentence_caps(w, textos)
        if meio < PRODUCT_MIN_MID or maiusc / meio < PRODUCT_CAPS_SHARE:
            continue
        nicho, chave, pureza = _guess(sup)
        forma = titulo_formas[w].most_common(1)[0][0]
        pags = len(paginas_of[w])
        produtos.append(
            Suggestion(
                term=w,
                display=forma,
                lang=lang or "*",
                niche_guess=nicho,
                key_guess=chave,
                kind_guess="produto",
                support=len(sup),
                pages=pags,
                lift=round(lifts[w], 2),
                countries=_countries(sup),
                examples=_examples(sup),
                origin=PRODUTO,
                score=_score(pags, lifts[w], pureza),
                reason=(
                    f"nome com maiúscula nos títulos de {len(titulo_paginas[w])} anunciantes; "
                    f"{len(sup)} anúncios, lift {lifts[w]:.1f}{_purity_note(nicho, pureza)}"
                ),
            )
        )
    nomes_produto = {s.term for s in produtos}

    # o n-grama com o nome do produto ("conheça o Gelatrim") fica por conta do produto
    cands = {g for g in cands if not nomes_produto.intersection(g.split())}
    keep = _consolidate(cands, support, docs_of)
    de_termos = _term_words(lexicon, lang)
    out: list[Suggestion] = []
    for g in keep:
        sup = [docs[i] for i in docs_of[g]]
        nicho, chave, pureza = _guess(sup)
        pags = len(paginas_of[g])
        lift = lifts[g]
        if lift >= STRONG_LIFT and pureza >= STRONG_PURITY and pags >= STRONG_PAGES:
            tipo = "forte"
        elif g in de_termos:
            continue  # "hair" de "hair loss": só volta sozinha se for forte ("hiperplasia")
        elif " " not in g and pureza < LOW_PURITY:
            tipo = "baixo"
        else:
            tipo = "medio"
        out.append(
            Suggestion(
                term=g,
                display=_display(g, (d.text for d in sup[:30])),
                lang=lang or "*",
                niche_guess=nicho,
                key_guess=chave,
                kind_guess=tipo,
                support=len(sup),
                pages=pags,
                lift=round(lift, 2),
                countries=_countries(sup),
                examples=_examples(sup),
                origin=MINERACAO,
                score=_score(pags, lift, pureza),
                reason=(
                    f"{len(sup)} anúncios de {pags} páginas; lift {lift:.1f}"
                    f"{_purity_note(nicho, pureza)}"
                ),
            )
        )
    out.extend(produtos)
    out.sort(key=lambda s: (-s.score, -s.support, s.term))
    return out[:limit]


# --------------------------------------------------------------------------- correções


def _lex_index(lexicon: Lexicon) -> dict[tuple[str, str | None], dict[str, Any]]:
    """(termo, nicho) -> linha do léxico de nicho (a de maior peso, sem negativo)."""
    idx: dict[tuple[str, str | None], dict[str, Any]] = {}
    for r in lexicon.rows:
        if r.get("dimension") != "nicho" or r.get("kind") in ("negativo", "emoji"):
            continue
        k = (r.get("term") or "", r.get("niche"))
        atual = idx.get(k)
        if atual is None or float(r.get("weight") or 0) > float(atual.get("weight") or 0):
            idx[k] = r
    return idx


def _match_at(run: Sequence[str], i: int, tw: Sequence[str], is_prefix: bool) -> bool:
    k = len(tw)
    if i + k > len(run):
        return False
    for j in range(k - 1):
        if run[i + j] != tw[j]:
            return False
    ultimo = run[i + k - 1]
    return ultimo.startswith(tw[-1]) if is_prefix else ultimo == tw[-1]


def _contexts(
    term: str, text: str | None, vocab: Vocabulary, *, is_prefix: bool = False
) -> list[str]:
    """O termo com as palavras em volta: até 2 palavras funcionais e uma de conteúdo, à
    direita ("vibrador de concreto") e à esquerda ("placa vibradora")."""
    tw = term.split()
    if not tw:
        return []
    out: list[str] = []
    for run in _runs(text, vocab):
        for i in range(len(run)):
            if not _match_at(run, i, tw, is_prefix):
                continue
            fim = i + len(tw)
            k = fim
            while k < len(run) and k - fim < 2 and not _border(run[k]):
                k += 1
            if k < len(run) and _border(run[k]):
                out.append(" ".join(run[i : k + 1]))
            k = i - 1
            while k >= 0 and i - 1 - k < 2 and not _border(run[k]):
                k -= 1
            if k >= 0 and _border(run[k]):
                out.append(" ".join(run[k:fim]))
    return list(dict.fromkeys(out))


def _hit_from_matched(it: Mapping[str, Any]) -> Hit:
    termo = str(it.get("term") or "")
    return Hit(
        term_id=None,
        concept=it.get("concept"),
        dimension=it.get("dimension") or "nicho",
        niche=it.get("niche"),
        key=it.get("key"),
        kind=it.get("kind") or "medio",
        weight=float(it.get("weight") or 0.0),
        field=it.get("field") or "ad",
        via_deobfuscation=bool(it.get("via_deobfuscation")),
        term=_normalize_term(termo),
        display=termo,
    )


def _ad_text(fb: FeedbackDoc) -> str:
    partes = [fb.fields.get(n) for n in ("ad", "link_description", "ocr")]
    return "\n".join(str(p) for p in partes if p)


def _negative_suggestions(
    fbs: Sequence[FeedbackDoc], lexicon: Lexicon, lang: str | None
) -> list[Suggestion]:
    """Correções "não é sensível" e "nicho errado": negativo com contexto e rebaixamento."""
    idx = _lex_index(lexicon)
    vocab = lexicon.vocab
    culpados: dict[tuple[str, str], dict[str, Any]] = {}
    for fb in fbs:
        if fb.verdict not in (VERDICT_NOT_SENSITIVE, VERDICT_WRONG_NICHE):
            continue
        vistos: set[tuple[str, str]] = set()
        for it in fb.matched:
            nicho = it.get("niche")
            if it.get("dimension") != "nicho" or not nicho:
                continue
            if it.get("kind") in ("negativo", "emoji") or it.get("field") == "ia":
                continue
            if fb.verdict == VERDICT_WRONG_NICHE and nicho == fb.primary_niche:
                continue
            termo = _normalize_term(it.get("term"))
            if not termo or (termo, nicho) in vistos:
                continue
            vistos.add((termo, nicho))
            linha = idx.get((termo, nicho)) or {}
            ent = culpados.setdefault(
                (termo, nicho),
                {
                    "display": linha.get("display") or it.get("term") or termo,
                    "kind": linha.get("kind") or it.get("kind"),
                    "key": linha.get("key") or it.get("key"),
                    "lang": linha.get("lang") or "*",
                    "docs": [],
                    "verdicts": Counter(),
                    "ctx": defaultdict(list),
                    "textos": {},
                },
            )
            ent["docs"].append(fb)
            ent["verdicts"][fb.verdict] += 1
            texto = fb.fields.get(it.get("field") or "ad") or _ad_text(fb)
            ent["textos"][fb.id] = texto
            for ctx in _contexts(termo, texto, vocab, is_prefix=bool(linha.get("is_prefix"))):
                ent["ctx"][ctx].append(fb)

    out: list[Suggestion] = []
    for (termo, nicho), ent in culpados.items():
        rotulo = _VERDICT_LABEL.get(ent["verdicts"].most_common(1)[0][0], "corrigido")
        contextos = []
        for ctx, lista in ent["ctx"].items():
            if any(
                h.kind == "negativo" and h.niche == nicho
                for h in match_terms(ctx, lexicon, lang=lang)
            ):
                continue  # o léxico já tem esse negativo
            if _is_brand(ctx):
                continue
            contextos.append((ctx, lista))
        contextos.sort(key=lambda cl: (-len({d.id for d in cl[1]}), -cl[0].count(" "), cl[0]))
        for ctx, lista in contextos[:2]:
            docs = list({d.id: d for d in lista}.values())
            out.append(
                Suggestion(
                    term=ctx,
                    display=_display(ctx, (ent["textos"].get(d.id) for d in docs)),
                    lang=lang or "*",
                    niche_guess=nicho,
                    key_guess=None,
                    kind_guess="negativo",
                    support=len(docs),
                    pages=len({d.page if d.page is not None else ("doc", d.id) for d in docs}),
                    lift=None,
                    countries=_countries(docs),
                    examples=_examples(docs),
                    origin=FEEDBACK,
                    score=float(len(docs)),
                    reason=f"contexto de “{ent['display']}” em anúncio marcado como {rotulo}",
                )
            )
        docs = list({d.id: d for d in ent["docs"]}.values())
        sem_contexto = not contextos
        if ent["kind"] in DEMOTABLE_KINDS and (len(docs) >= 2 or sem_contexto):
            out.append(
                Suggestion(
                    term=termo,
                    display=str(ent["display"]),
                    lang=ent["lang"] or "*",
                    niche_guess=nicho,
                    key_guess=ent["key"],
                    kind_guess="baixo",
                    support=len(docs),
                    pages=len({d.page if d.page is not None else ("doc", d.id) for d in docs}),
                    lift=None,
                    countries=_countries(docs),
                    examples=_examples(docs),
                    origin=FEEDBACK,
                    score=float(len(docs)),
                    reason=(
                        f"“{ent['display']}” ({ent['kind']}) causou {len(docs)} acerto(s) "
                        f"corrigido(s) como {rotulo}: rebaixar para baixo"
                    ),
                )
            )
    return out


def _missed_suggestions(
    fbs: Sequence[FeedbackDoc],
    lexicon: Lexicon,
    background_docs: Iterable[Any],
    *,
    lang: str | None,
    cfg: Mapping[str, Any] | None,
    per_creative: int,
    per_niche: int,
    min_lift: float,
    max_n: int,
) -> list[Suggestion]:
    """Correções "certo" e "nicho errado" de anúncio sensível que a regra sozinha não põe no
    nicho: os n-gramas do anúncio viram sugestão de termo novo."""
    vocab = lexicon.vocab
    perdidos: list[tuple[FeedbackDoc, list[str], str]] = []
    for fb in fbs:
        if fb.verdict not in (VERDICT_OK, VERDICT_WRONG_NICHE):
            continue
        if fb.status != SENSIVEL or not fb.primary_niche:
            continue
        hits = [_hit_from_matched(it) for it in fb.matched if it.get("field") != "ia"]
        res = classify_hits(hits, cfg)
        if res.status == SENSIVEL and fb.primary_niche in res.niches:
            continue  # a regra já pega
        texto = _ad_text(fb)
        ordem: list[str] = []
        for run in _runs(texto, vocab):
            for g in sorted(_ngrams([run], max_n), key=lambda x: " ".join(run).find(x)):
                if g not in ordem:
                    ordem.append(g)
        ordem = [g for g in ordem if not _is_brand(g) and not _known(g, lexicon, lang)]
        if ordem:
            perdidos.append((fb, ordem, texto))
    if not perdidos:
        return []

    suporte: Counter[tuple[str, str]] = Counter()
    for fb, grams, _t in perdidos:
        for g in set(grams):
            suporte[(fb.primary_niche or "", g)] += 1
    alvo = {g for _fb, grams, _t in perdidos for g in grams}
    firsts = {g.split(" ", 1)[0] for g in alvo}
    nb = 0
    bg_count: Counter[str] = Counter()
    for raw in background_docs:
        d = as_doc(raw)
        nb += 1
        bg_count.update(_ngrams(_runs(d.text, vocab), max_n, firsts) & alvo)
    n_perdidos = len(perdidos)

    def lift_de(nicho: str, g: str) -> float | None:
        if nb == 0:
            return None
        return _lift(suporte[(nicho, g)], n_perdidos, bg_count[g], nb)

    escolhidos: dict[tuple[str, str], dict[str, Any]] = {}
    por_nicho: Counter[str] = Counter()
    pref_n = {2: 0, 1: 1, 3: 2, 4: 3}
    for fb, grams, texto in perdidos:
        nicho = fb.primary_niche or ""
        ranking = []
        for pos, g in enumerate(grams):
            lf = lift_de(nicho, g)
            if lf is not None and lf < min_lift:
                continue
            ranking.append(
                (-suporte[(nicho, g)], -(lf or 0.0), pref_n.get(g.count(" ") + 1, 9), pos, g)
            )
        ranking.sort()
        usados: list[set[str]] = []
        n_doc = 0
        for *_r, g in ranking:
            if n_doc >= per_creative:
                break
            palavras = set(g.split())
            if any(palavras & u for u in usados):
                continue
            chave = (nicho, g)
            if chave not in escolhidos:
                if por_nicho[nicho] >= per_niche:
                    continue
                por_nicho[nicho] += 1
                escolhidos[chave] = {"docs": [], "textos": [], "lift": lift_de(nicho, g)}
            escolhidos[chave]["docs"].append(fb)
            escolhidos[chave]["textos"].append(texto)
            usados.append(palavras)
            n_doc += 1

    out: list[Suggestion] = []
    for (nicho, g), ent in escolhidos.items():
        docs = ent["docs"]
        chaves = Counter(d.primary_subniche for d in docs if d.primary_subniche)
        lf = ent["lift"]
        out.append(
            Suggestion(
                term=g,
                display=_display(g, ent["textos"]),
                lang=lang or "*",
                niche_guess=nicho or None,
                key_guess=chaves.most_common(1)[0][0] if chaves else None,
                kind_guess="medio",
                support=len(docs),
                pages=len({d.page if d.page is not None else ("doc", d.id) for d in docs}),
                lift=round(lf, 2) if lf is not None else None,
                countries=_countries(docs),
                examples=_examples(docs),
                origin=FEEDBACK,
                score=float(len(docs)),
                reason="anúncio marcado como sensível pelo usuário que a regra não pegou",
            )
        )
    return out


def feedback_suggestions(
    rows: Iterable[Any],
    lexicon: Lexicon,
    background_docs: Iterable[Any] = (),
    *,
    lang: str | None = None,
    cfg: Mapping[str, Any] | None = None,
    per_creative: int = 3,
    per_niche: int = 10,
    min_lift: float = 3.0,
    max_n: int = MAX_N,
) -> list[Suggestion]:
    """Sugestões que nascem das correções do usuário (ver o topo do módulo).

    `rows`: `FeedbackDoc` (ou dicts com `id`/`creative_id`, `verdict`/`user_verdict`, `status`,
    `primary_niche`, `primary_subniche`, `matched`, `fields`, `page`, `countries`) de um mesmo
    idioma `lang`. `background_docs` (opcional) serve para o lift dos termos novos.
    """
    fbs = [as_feedback(r) for r in rows]
    fbs = [fb for fb in fbs if fb.verdict in _VERDICT_LABEL]
    if not fbs:
        return []
    out = _negative_suggestions(fbs, lexicon, lang)
    out.extend(
        _missed_suggestions(
            fbs,
            lexicon,
            background_docs,
            lang=lang,
            cfg=cfg,
            per_creative=per_creative,
            per_niche=per_niche,
            min_lift=min_lift,
            max_n=max_n,
        )
    )
    out.sort(key=lambda s: (-s.score, s.kind_guess, s.term))
    return out
