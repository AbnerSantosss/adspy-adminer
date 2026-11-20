"""Normalização de texto para o léxico de nichos sensíveis (plano v5, §2.1 do dicionário).

Três modos, todos devolvendo palavras separadas por um espaço:

- `deobfuscate` (texto de anúncio): desfaz os disfarces comuns, como letras de fantasia
  (𝐯𝐢𝐚𝐠𝐫𝐚, ｖｉａｇｒａ, Ⓥⓘⓐ), cirílico misturado (сiаlis), leet (3magrecer, c1alis), letras
  separadas (v.i.a.g.r.a, v i a g r a), caractere invisível no meio da palavra e letras
  esticadas (emagreceeeer). Só junta ou troca quando o resultado é palavra conhecida do léxico.
- `normalize_plain` (o texto como está): sem acento, minúsculo, só letras e números. É o que
  um LIKE veria; serve para saber se um acerto só existiu por causa dos disfarces.
- `normalize_term` (termo do léxico): a forma gravada em `lexicon_terms.term`.

Tokens que sobrevivem: `[a-z0-9]+`, número seguido de `+` ("50+"), `%` e cada emoji.
"""

from __future__ import annotations

import itertools
import re
import unicodedata
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any

# ---------------------------------------------------------------------------
# Palavras genéricas que nunca contam como "conhecidas" (não justificam juntar peças nem
# marcam disfarce). Já sem acento e minúsculas.
# ---------------------------------------------------------------------------
STOPWORDS: frozenset[str] = frozenset(
    """
    para pela pelo pelas pelos como mais menos muito muita muitos muitas mesmo mesma isso isto
    esse essa este esta aqui agora hoje ainda onde quando porque quem voce voces seus suas
    nosso nossa todo toda todos todas cada depois antes sobre entre contra desde apos tambem
    nada tudo algo alguem sempre nunca cama hora horas homem homens mulher mulheres natural
    naturais sexual sexuais masculino masculina feminino feminina corpo agua dias noite noites
    vida saude forma coisa coisas pessoa pessoas gente anos semana semanas minutos tempo casa
    produto produtos compra compre frete gratis oferta desconto aproveite clique saiba link site
    loja melhor melhores grande novo nova real reais preco valor problema problemas resultado
    resultados metodo segredo
    pero esto esos esas hasta donde quien usted ustedes nuestro nuestra hombre hombres mujer
    mujeres cuerpo noche salud ahora precio
    with your from that this these those have more most very what when where which while about
    after before into over under only just also every each them they their there here will
    would could should been being does done make made body water days night life health time
    today free offer price male female women woman mens hour hours
    come piu questo questa tutto tutti ogni sono della delle dello degli nella nelle uomo uomini
    donna donne acqua giorni notte salute naturale sessuale maschile oggi offerta prezzo
    pour avec dans sans plus tous tout toute toutes cette votre notre nous vous homme hommes
    femme femmes corps jours nuit sante naturel naturelle sexuel sexuelle masculin gratuit
    offre prix
    oder aber eine einer einen einem nicht mehr sehr auch noch nach ohne fuer uber ueber ihre
    deine dein unser mann manner maenner frau frauen korper wasser tage nacht leben gesundheit
    naturlich sexuell heute angebot preis
    """.split()
)

# ---------------------------------------------------------------------------
# Tabelas de caracteres
# ---------------------------------------------------------------------------
_SENT = "\x1f"  # separador "juntável" que substitui o caractere invisível no modo deob

_SILENT = [0x00AD, 0xFE0E, 0xFE0F, 0x20E3, 0x2640, 0x2642, *range(0x1F3FB, 0x1F400)]
_ZERO_WIDTH = [0x200B, 0x200C, 0x200D, 0x2060, 0xFEFF, 0x180E]

# pontuação e letras que o NFKD não resolve sozinho
_PRE: dict[int, str | None] = {
    **{ord(c): "'" for c in "´ʼ’‘ʹ′"},
    **{cp: "-" for cp in (0x2010, 0x2011, 0x2012, 0x2013, 0x2014, 0x2015, 0x2212)},
    **{ord(c): None for c in "™®©℠"},
    **{ord(c): r for c, r in (
        ("œ", "oe"), ("Œ", "oe"), ("æ", "ae"), ("Æ", "ae"), ("ø", "o"), ("Ø", "o"),
        ("ł", "l"), ("Ł", "l"), ("đ", "d"), ("Đ", "d"), ("ı", "i"),
    )},
}


def _table(zero_width: str | None) -> dict[int, str | None]:
    t: dict[int, str | None] = {cp: None for cp in _SILENT}
    t.update({cp: zero_width for cp in _ZERO_WIDTH})
    t.update(_PRE)
    return t


_T_DEOB = _table(_SENT)
_T_PLAIN = _table(" ")
_T_TERM = _table(None)


def _fancy_letters() -> dict[int, str]:
    """Letras de fantasia → letra comum (minúscula)."""
    m: dict[int, str] = {}
    for cp in range(0x1D400, 0x1D800):  # alfanuméricos matemáticos (negrito, itálico, script…)
        nf = unicodedata.normalize("NFKC", chr(cp))
        if len(nf) == 1 and nf.isascii() and nf.isalnum():
            m[cp] = nf.lower()
    for cp in (*range(0xFF10, 0xFF1A), *range(0xFF21, 0xFF3B), *range(0xFF41, 0xFF5B)):
        m[cp] = unicodedata.normalize("NFKC", chr(cp)).lower()  # largura total
    for cp in range(0x24B6, 0x24EA):  # Ⓐ … ⓩ
        m[cp] = unicodedata.normalize("NFKC", chr(cp)).lower()
    for base in (0x1F110, 0x1F130, 0x1F150, 0x1F170):  # 🄐 🄰 🅐 🅰 (entre parênteses, quadrado…)
        for i in range(26):
            m[base + i] = chr(ord("a") + i)
    for c, r in zip("ᴀʙᴄᴅᴇꜰɢʜɪᴊᴋʟᴍɴᴏᴘǫʀꜱᴛᴜᴠᴡʏᴢ", "abcdefghijklmnopqrstuvwyz", strict=True):
        m[ord(c)] = r
    return m


_FANCY = _fancy_letters()
_FANCY_LETTER: dict[int, str] = dict(_FANCY)
_FANCY_SPACE: dict[int, str] = {cp: " " for cp in _FANCY}

# cirílico e grego parecidos com letras latinas (só trocados em bloco misturado com latino)
_CONFUSABLES: dict[int, str] = {
    ord(c): r
    for c, r in zip(
        "аАвВеЕкКмМнНоОрРсСтТуУхХіІјЈѕЅԁһӏ"
        "αΑβΒεΕζΖηΗιΙκΚμΜνΝοΟρΡτΤυΥχΧ",
        "aabbeekkmmhhooppcctty yxxiijjssdhl"
        "aabbeezznhiikkumvnooppttuyxx".replace(" ", ""),
        strict=True,
    )
}
_CONF_RE = re.compile("[" + "".join(chr(cp) for cp in _CONFUSABLES) + "]")
_LATIN_RE = re.compile("[A-Za-z]")

_MARKS = re.compile("[̀-ͯ᪰-᫿᷀-᷿⃐-⃿︠-︯]")

_EMO = "←-⇿⌀-⏿■-➿⬀-⯿\U0001f000-\U0001faff"
_L = "@$!"  # leet que só vale no meio da palavra
_S = ".-'*_·•~|/^`" + _SENT  # separadores dentro de um bloco
_L_ESC = re.escape(_L)
_S_ESC = "".join(re.escape(c) for c in _S)

_DISALLOW_DEOB = re.compile(f"[^a-z0-9{_L_ESC}+%{_S_ESC}{_EMO}\\s]")
_PLUS_BAD = re.compile(r"(?<![0-9])\+")
_PARTS = re.compile(f"(?P<emo>[{_EMO}])|(?P<pct>%)|(?P<seg>[a-z0-9{_L_ESC}+{_S_ESC}]+)")
_SEP_RE = re.compile(f"[{_S_ESC}]+")
_SEP_CHAR = re.compile(f"[{_S_ESC}]")
_TOKEN = re.compile(f"[a-z0-9]*[0-9]\\+|[a-z0-9]+|%|[{_EMO}]")
_TRIPLE = re.compile(r"([a-z])\1\1")
_TRIPLE_RUN = re.compile(r"([a-z])\1{2,}")
_ALNUM1 = frozenset("abcdefghijklmnopqrstuvwxyz0123456789")

_LEET = {
    "0": "o", "1": "il", "3": "e", "4": "a", "5": "s", "7": "t", "8": "b", "9": "g",
    "@": "a", "$": "s", "!": "i",
}
_LEET_ABORT = frozenset("26")
_MAX_CANDIDATES = 64
_MAX_LEET = 4
_MAX_RUNS = 4
_JOIN_RUN_LIMIT = 40
_JOIN_WINDOW_MAX = 24


def _unicode_fold(s: str) -> str:
    """casefold → NFKD → sem marcas de acento."""
    return _MARKS.sub("", unicodedata.normalize("NFKD", s.casefold()))


# ---------------------------------------------------------------------------
# Vocabulário: o que conta como palavra conhecida
# ---------------------------------------------------------------------------
@dataclass(frozen=True, eq=False)
class Vocabulary:
    """Palavras do léxico usadas para decidir junções e marcar disfarce.

    - `words`: palavras (≥4 letras, fora de STOPWORDS) de todos os termos ativos;
    - `niche_words`: o mesmo, só dos termos da dimensão `nicho` (sem negativo nem emoji);
    - `phrases`: toda sequência contígua de ≥2 palavras dos termos ("anti idade");
    - `prefixes` / `niche_prefixes`: radicais (≥5 letras) dos termos com prefixo, por tamanho.
    """

    words: frozenset[str] = frozenset()
    niche_words: frozenset[str] = frozenset()
    phrases: frozenset[str] = frozenset()
    prefixes: Mapping[int, frozenset[str]] = field(default_factory=dict)
    niche_prefixes: Mapping[int, frozenset[str]] = field(default_factory=dict)

    def known(self, w: str) -> str | None:
        """'exact' se a palavra está no léxico, 'prefix' se começa com um radical, senão None."""
        if len(w) >= 4 and w in self.words:
            return "exact"
        for size, stems in self.prefixes.items():
            if len(w) >= size and w[:size] in stems:
                return "prefix"
        return None

    def is_niche(self, w: str) -> bool:
        if w in self.niche_words:
            return True
        for size, stems in self.niche_prefixes.items():
            if len(w) >= size and w[:size] in stems:
                return True
        return False


def _get(row: Any, name: str, default: Any = None) -> Any:
    if isinstance(row, Mapping):
        return row.get(name, default)
    return getattr(row, name, default)


def _content_word(w: str) -> bool:
    return w not in STOPWORDS and not w.isdigit() and any(c.isalpha() for c in w)


def build_vocabulary(rows: Iterable[Any]) -> Vocabulary:
    """Monta o vocabulário a partir das linhas do léxico (dicts ou objetos LexiconTerm)."""
    words: set[str] = set()
    niche_words: set[str] = set()
    phrases: set[str] = set()
    prefixes: dict[int, set[str]] = {}
    niche_prefixes: dict[int, set[str]] = {}
    for row in rows:
        if not _get(row, "active", True):
            continue
        kind = _get(row, "kind")
        term = _get(row, "term") or ""
        if kind == "emoji" or not term:
            continue
        ws = term.split()
        is_prefix = bool(_get(row, "is_prefix", False))
        niche = _get(row, "dimension") == "nicho" and kind != "negativo"
        for n in range(2, len(ws) + 1):
            for i in range(len(ws) - n + 1):
                phrases.add(" ".join(ws[i : i + n]))
        for j, w in enumerate(ws):
            if is_prefix and j == len(ws) - 1:
                if len(w) >= 5 and _content_word(w):
                    prefixes.setdefault(len(w), set()).add(w)
                    if niche:
                        niche_prefixes.setdefault(len(w), set()).add(w)
                continue
            if len(w) >= 4 and _content_word(w):
                words.add(w)
                if niche:
                    niche_words.add(w)
    return Vocabulary(
        words=frozenset(words),
        niche_words=frozenset(niche_words),
        phrases=frozenset(phrases),
        prefixes={k: frozenset(v) for k, v in sorted(prefixes.items())},
        niche_prefixes={k: frozenset(v) for k, v in sorted(niche_prefixes.items())},
    )


_VOCAB: Vocabulary | None = None


def set_vocabulary(vocab: Vocabulary | None) -> None:
    """Troca o vocabulário padrão (o `store` chama ao carregar o léxico do banco)."""
    global _VOCAB
    _VOCAB = vocab


def get_vocabulary() -> Vocabulary:
    """Vocabulário padrão; sem carga do banco, vem da semente estática (sem tocar no banco)."""
    global _VOCAB
    if _VOCAB is None:
        from adspy.lexicon.static import static_lexicon

        _VOCAB = static_lexicon().vocab
    return _VOCAB


# ---------------------------------------------------------------------------
# Palavras disfarçadas: leet e letras esticadas
# ---------------------------------------------------------------------------
def _elongations(w: str) -> list[str]:
    runs = list(_TRIPLE_RUN.finditer(w))[:_MAX_RUNS]
    if not runs:
        return [w]
    out = []
    for combo in itertools.product((1, 2), repeat=len(runs)):
        parts, last = [], 0
        for m, k in zip(runs, combo, strict=True):
            parts.append(w[last : m.start()])
            parts.append(m.group(1) * k)
            last = m.end()
        parts.append(w[last:])
        out.append("".join(parts))
    return out


def _candidates(core: str) -> tuple[list[str], bool]:
    """Leituras possíveis (leet e alongamento) e se só vale acerto exato (dígito no fim)."""
    n_leet = sum(1 for ch in core if ch in _LEET or ch in _LEET_ABORT)
    has_triple = _TRIPLE.search(core) is not None
    if not n_leet and not has_triple:
        return [], False
    exact_only = False
    if n_leet:
        if any(ch in _LEET_ABORT for ch in core):
            return [], False
        letters = sum(1 for ch in core if "a" <= ch <= "z")
        if letters < 3 or n_leet > _MAX_LEET:
            return [], False
        exact_only = core[-1].isdigit()
        bases = [""]
        for ch in core:
            opts = _LEET.get(ch, ch)
            bases = [b + o for b in bases for o in opts][:_MAX_CANDIDATES]
    else:
        bases = [core]
    out: list[str] = []
    for b in bases:
        out.extend(_elongations(b))
        if len(out) >= _MAX_CANDIDATES:
            break
    return out[:_MAX_CANDIDATES], exact_only


def _resolve(w: str, vocab: Vocabulary) -> tuple[str, str] | None:
    """Lê `w` como palavra conhecida (direta, leet ou esticada): (palavra, 'exact'|'prefix')."""
    core = w.strip(_L)
    if not core:
        return None
    kind = vocab.known(core)
    if kind == "exact":
        return core, kind
    cands, exact_only = _candidates(core)
    best_prefix = (core, kind) if kind else None
    for c in cands:
        k = vocab.known(c)
        if k == "exact":
            return c, k
        if k and best_prefix is None and not exact_only:
            best_prefix = (c, k)
    return best_prefix


def _fix_piece(p: str, vocab: Vocabulary) -> tuple[list[str], bool]:
    """Uma peça sem separador: (tokens, mudou?). Palavra desconhecida fica como no plain."""
    if "+" in p:
        return _TOKEN.findall(p), False
    core = p.strip(_L)
    if not core:
        return [], False
    if core.isalpha():
        if not _TRIPLE.search(core):
            return [core], False
    elif core.isdigit():
        return [core], False
    r = _resolve(core, vocab)
    if r is not None and r[0] != core:
        return [r[0]], True
    return _TOKEN.findall(core), False


# ---------------------------------------------------------------------------
# Modo deob
# ---------------------------------------------------------------------------
def _segment(seg: str, vocab: Vocabulary, out: list[str]) -> tuple[bool, bool]:
    """Um trecho de letras e separadores ("v.i.a.g.r.a", "anti-idade"): junta ou separa."""
    pieces = [p for p in _SEP_RE.split(seg) if p]
    if not pieces:
        return False, False
    if len(pieces) > 1 and not any("+" in p for p in pieces):
        # 1. frase conhecida do léxico: separa sem marcar ("anti-idade" → "anti idade")
        if " ".join(pieces) not in vocab.phrases:
            joined = "".join(pieces)
            # 2. letras soltas (≥4) que formam palavra conhecida
            if len(pieces) >= 4 and all(len(p) == 1 for p in pieces):
                r = _resolve(joined, vocab)
                if r is not None:
                    out.append(r[0])
                    return True, vocab.is_niche(r[0])
            seps = set(_SEP_CHAR.findall(seg))
            # 3. hífen ou apóstrofo com peça de uma letra separa ("d'agua", "e-book")
            if not (seps <= {"-", "'"} and any(len(p) == 1 for p in pieces)):
                # 4. junção conhecida exata, ou por radical quando nenhuma peça é conhecida
                r = _resolve(joined, vocab)
                if r is not None and (
                    r[1] == "exact" or not any(_resolve(p, vocab) for p in pieces)
                ):
                    out.append(r[0])
                    return True, vocab.is_niche(r[0])
    # 5. separa (cada peça ainda pode ser leet ou esticada)
    changed = obf = False
    for p in pieces:
        toks, c = _fix_piece(p, vocab)
        out.extend(toks)
        if c:
            changed = True
            obf = obf or any(vocab.is_niche(t) for t in toks)
    return changed, obf


def _deob_block(b: str, vocab: Vocabulary, out: list[str]) -> tuple[bool, bool]:
    touched = False
    if b.isascii():
        s = b.lower()
    else:
        s = b.translate(_T_DEOB)
        t = s.translate(_FANCY_LETTER)
        if t != s:
            touched, s = True, t
        if _CONF_RE.search(s) and _LATIN_RE.search(s):
            touched, s = True, s.translate(_CONFUSABLES)
        s = _unicode_fold(s)
    s = _DISALLOW_DEOB.sub(" ", s)
    if "+" in s:
        s = _PLUS_BAD.sub(" ", s)
    start = len(out)
    changed = touched
    obf = False
    for m in _PARTS.finditer(s):
        if m.lastgroup == "seg":
            c, o = _segment(m.group(), vocab, out)
            changed = changed or c
            obf = obf or o
        else:
            out.append(m.group())
    if touched and not obf:
        obf = any(vocab.is_niche(t) for t in out[start:])
    return changed, obf


def _join_singles(toks: list[str], vocab: Vocabulary) -> tuple[bool, bool]:
    """Junta corridas de ≥4 tokens de uma letra ("v i a g r a"), janela maior primeiro."""
    n = len(toks)
    res: list[str] = []
    changed = obf = False
    i = 0
    while i < n:
        if toks[i] not in _ALNUM1:
            res.append(toks[i])
            i += 1
            continue
        j = i
        while j < n and toks[j] in _ALNUM1:
            j += 1
        run = toks[i:j]
        if len(run) < 4:
            res.extend(run)
            i = j
            continue
        limit = min(len(run), _JOIN_RUN_LIMIT)
        k = 0
        while k < len(run):
            hit = None
            if k <= limit - 4:
                for size in range(min(limit - k, _JOIN_WINDOW_MAX), 3, -1):
                    r = _resolve("".join(run[k : k + size]), vocab)
                    if r is not None:
                        hit = (r[0], size)
                        break
            if hit is None:
                res.append(run[k])
                k += 1
            else:
                res.append(hit[0])
                changed = True
                obf = obf or vocab.is_niche(hit[0])
                k += hit[1]
        i = j
    if changed:
        toks[:] = res
    return changed, obf


def _deobfuscate(text: str | None, vocab: Vocabulary) -> tuple[str, bool, bool]:
    """(texto normalizado, tinha disfarce em palavra de nicho?, mudou algo em relação ao plain?)."""
    if not text:
        return "", False, False
    toks: list[str] = []
    changed = obf = False
    for b in text.split():
        if b.isascii() and b.isalpha():
            w = b.lower()
            if not _TRIPLE.search(w):
                toks.append(w)
                continue
        c, o = _deob_block(b, vocab, toks)
        changed = changed or c
        obf = obf or o
    if len(toks) >= 4:
        c, o = _join_singles(toks, vocab)
        changed = changed or c
        obf = obf or o
    return " ".join(toks), obf, changed


def deobfuscate(text: str | None, vocab: Vocabulary | None = None) -> tuple[str, bool]:
    """Normaliza um texto desfazendo disfarces: (texto normalizado, tinha disfarce?).

    O segundo valor só é verdadeiro quando o disfarce produziu uma palavra de nicho
    (ex.: "3magrecer", "v.i.a.g.r.a", "𝐯𝐢𝐚𝐠𝐫𝐚"); "COVID-19" ou "R$ 197" não marcam.
    """
    norm, obf, _ = _deobfuscate(text, vocab or get_vocabulary())
    return norm, obf


# ---------------------------------------------------------------------------
# Modos plain e term
# ---------------------------------------------------------------------------
def normalize_plain(text: str | None) -> str:
    """O texto sem acento e minúsculo, sem desfazer disfarce (letra de fantasia vira espaço)."""
    if not text:
        return ""
    toks: list[str] = []
    for b in text.split():
        if b.isascii():
            if b.isalnum():
                toks.append(b.lower())
                continue
            s = b.lower()
        else:
            s = _unicode_fold(b.translate(_T_PLAIN).translate(_FANCY_SPACE))
        toks.extend(_TOKEN.findall(s))
    return " ".join(toks)


def normalize_term(term: str | None) -> str:
    """Forma normalizada de um termo do léxico (a gravada em `lexicon_terms.term`)."""
    if not term:
        return ""
    s = _unicode_fold(term.translate(_T_TERM).translate(_FANCY_LETTER))
    return " ".join(_TOKEN.findall(s))
