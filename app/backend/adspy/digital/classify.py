"""Classificador de produto digital (plano v7). Função pura: não toca no banco.

`classify_digital` olha o texto do anúncio, o link, a página de venda e a classificação sensível
de um criativo e diz se ele:

- `origin="digital"`: já vende um produto digital (ebook, guia, PDF, receitas, protocolo,
  desafio de N dias, plano, curso, planilha, app/quiz, áudio);
- `origin="angulo"`: vende outra coisa (em geral suplemento de nicho sensível), mas o ângulo é um
  truque, receita ou ritual caseiro que cabe num ebook ("pink salt trick", "truque da gelatina").

Devolve None quando não é nenhum dos dois. Sinais em pt, en, es e fr. Os textos de `signals`
aparecem na tela, em português. Ver [[plano-v7-escalando-e-digitais]].
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlsplit

VERSION = 1

ORIGIN_DIGITAL = "digital"
ORIGIN_ANGULO = "angulo"

MIN_DIGITAL = 40  # certeza mínima para dizer que o anúncio vende produto digital
MIN_ANGULO = 40  # idem para o ângulo que vira ebook


@dataclass
class DigitalResult:
    origin: str  # digital | angulo
    format: str  # ebook | guia | receita | protocolo | desafio | plano | curso | planilha | ...
    score: float  # 0-100: certeza da classificação
    ebook_score: float  # 0-100: facilidade de virar ebook
    lang: str | None = None
    platform: str | None = None
    price: float | None = None
    currency: str | None = None
    signals: list[str] = field(default_factory=list)


# ------------------------------------------------------------------ texto


def _fold_char(ch: str) -> str:
    """Um caractere minúsculo e sem acento, sempre com o mesmo tamanho (1 para 1)."""
    base = unicodedata.normalize("NFKD", ch)[:1].lower()
    return base if len(base) == 1 else ch


def fold(text: str | None) -> str:
    """Texto minúsculo e sem acento, do mesmo tamanho do original (os trechos casam por posição)."""
    return "".join(_fold_char(c) for c in text or "")


_URL = re.compile(r"(?:https?://|www\.)\S+", re.I)


def _sem_urls(text: str) -> str:
    """Troca URLs por espaços do mesmo tamanho ("...bula.pdf" não vale como 'PDF')."""
    return _URL.sub(lambda m: " " * len(m.group(0)), text)


def _rx(*partes: str) -> re.Pattern[str]:
    return re.compile("|".join(f"(?:{p})" for p in partes))


# ------------------------------------------------------------------ formatos
# (formato, força, padrão). Força: 3 = forte, 2 = média, 1 = fraca. Os padrões rodam sobre o
# texto já sem acento e minúsculo.
N = r"\d{1,3}"
FORMAT_RULES: list[tuple[str, int, re.Pattern[str]]] = [
    ("ebook", 3, _rx(r"\be-?books?\b", r"\blivro digital\b", r"\blibro digital\b",
                     r"\blivre (?:numerique|electronique)\b", r"\bebook\b")),
    ("ebook", 3, _rx(r"\b(?:em|en|in) pdf\b", r"\bpdf (?:digital|completo|complet)\b")),
    ("ebook", 2, _rx(r"\bpdf\b")),
    ("receita", 3, _rx(
        rf"\b{N} (?:receitas|recipes|recettes|recetas)\b",
        r"\b(?:livro|caderno|ebook|e-book|guia) de receitas\b", r"\bcookbook\b",
        r"\brecipe (?:book|guide|ebook)\b", r"\brecetario\b", r"\blivre de recettes\b",
        r"\blibro de recetas\b",
    )),
    ("receita", 2, _rx(r"\breceitas\b", r"\brecipes\b", r"\brecettes\b", r"\brecetas\b")),
    ("desafio", 3, _rx(
        rf"\bdesafio (?:de )?{N} dias\b", rf"\b{N}[- ]?days? challenge\b",
        rf"\bdefi (?:de )?{N} jours\b", rf"\breto (?:de )?{N} dias\b",
        rf"\bchallenge (?:de )?{N} (?:jours|dias)\b", rf"\b{N}[- ]day reset\b",
    )),
    ("protocolo", 3, _rx(
        rf"\bprotocolo (?:de )?{N} dias\b", rf"\b{N}[- ]day protocol\b",
        rf"\bprotocole (?:de )?{N} jours\b",
    )),
    ("protocolo", 1, _rx(r"\bprotocol[oe]?s?\b")),  # sozinho é comum em clínica
    ("plano", 3, _rx(
        rf"\bplano (?:alimentar )?(?:de )?{N} dias\b", r"\bplano alimentar\b",
        r"\bmeal plans?\b", rf"\b{N}[- ]day (?:meal |diet |eating )?plan\b",
        rf"\bprogramme (?:de )?{N} jours\b", rf"\bplan (?:de )?{N} dias\b",
        r"\bcardapio (?:semanal|de \d{1,3} dias)\b", r"\bplan de comidas\b",
    )),
    ("guia", 2, _rx(r"\bguias?\b", r"\bguides?\b", r"\bmanual (?:completo|pratico)\b")),
    ("outro", 1, _rx(r"\bmetodo\b", r"\bmethode\b", r"\bmethod\b")),
    ("curso", 3, _rx(r"\bcurso (?:online|completo|gravado)\b", r"\bonline course\b",
                     r"\bformation (?:en ligne|complete)\b", r"\bcurso en linea\b")),
    ("curso", 2, _rx(r"\bcursos?\b", r"(?<!of )\bcourses?\b", r"\bformation\b",
                     r"\bvideo ?aulas?\b")),
    ("curso", 1, _rx(r"\bmasterclass\b")),
    ("planilha", 2, _rx(r"\bplanilhas?\b", r"\bprintables?\b", r"\bworkbooks?\b",
                        r"\bplantillas?\b", r"\bplanners? (?:digita|imprim)")),
    ("planilha", 1, _rx(r"\btemplates?\b")),
    ("audio", 2, _rx(r"\baudio ?books?\b", r"\baudiolivros?\b", r"\baudiolibros?\b",
                     r"\bmeditacao guiada\b", r"\bguided meditations?\b",
                     r"\bmeditation guidee\b", r"\bmeditacion guiada\b")),
    # "quiz" fica de fora: na página de venda quase sempre é o funil, não o produto
    ("app", 1, _rx(r"\bapp\b", r"\baplicativo\b", r"\bapplication mobile\b")),
    ("comunidade", 1, _rx(r"\bcomunidade\b", r"\bcommunity\b", r"\bcomunidad\b",
                          r"\bmembership\b", r"\bgrupo vip\b")),
]

FORMAT_LABEL = {
    "ebook": "ebook", "guia": "guia", "receita": "receitas", "protocolo": "protocolo",
    "desafio": "desafio", "plano": "plano", "curso": "curso", "planilha": "planilha",
    "app": "app", "audio": "áudio", "comunidade": "comunidade", "outro": "método",
}

# entrega digital: "acesso imediato", "instant access", "téléchargement"...
DELIVERY = _rx(
    r"\bacesso imediato\b", r"\bacesso vitalicio\b", r"\breceba (?:no|por) e-?mail\b",
    r"\bbaixe (?:agora|ja|gratis)\b", r"\bproduto digital\b", r"\b100% digital\b",
    r"\binstant (?:access|download)\b", r"\bdigital (?:download|product|copy)\b",
    r"\bdownload (?:now|instantly|immediately|imediato)\b", r"\bdownload\b",
    r"\bacces immediat\b", r"\btelechargement\b", r"\btelecharge[rz]\b", r"\bproduit numerique\b",
    r"\bacceso inmediato\b", r"\bdescarga (?:inmediata|instantanea|gratis)\b", r"\bdescargar?\b",
    r"\bproducto digital\b",
)

# produto físico: frasco, cápsula, frete... (com estes, plataforma sozinha não basta)
PHYSICAL = _rx(
    r"\bfrascos?\b", r"\bcapsulas?\b", r"\bcomprimidos?\b", r"\bgomas?\b",
    r"\bbottles?\b", r"\bjars?\b", r"\bcapsules?\b", r"\bpills?\b", r"\bgumm(?:y|ies)\b",
    r"\bgelules?\b", r"\bflacons?\b", r"\bfrete gratis\b", r"\bfree shipping\b",
    r"\bships? (?:free|today|fast)\b", r"\blivraison (?:gratuite|offerte)\b",
    r"\benvio gratis\b", r"\bpague na entrega\b", r"\bpaga al recibir\b",
    r"\bchuveiro\b", r"\bshower ?heads?\b", r"\bfiltro de agua\b", r"\bskincare\b",
    r"\bserum\b", r"\bsabonete\b", r"\bskin ?care\b", r"\bgotas\b", r"\bgouttes\b",
)
# brinde: "ganhe um ebook grátis", "free gifts" (ebook só de brinde é sinal fraco)
GIFT = _rx(
    r"\b(?:free|bonus) (?:e-?book|guide|gifts?)\b", r"\be-?book (?:gratis|gratuito|free|offert)\b",
    r"\bde brinde\b", r"\bbrindes?\b", r"\bfree gifts?\b", r"\bganhe (?:um|o) e-?book\b",
    r"\bcadeau\b", r"\bregalo\b",
)
# casos que nunca são produto digital nem ângulo (falsos positivos medidos no banco)
HARD_NO: list[tuple[str, re.Pattern[str]]] = [
    ("Bula de remédio (farmacêutica)", _rx(
        r"\bprescribing information\b", r"\bimportant safety information\b",
        r"\bmedication guide\b", r"\bboxed warning\b", r"\bbula\b")),
    ("Podcast", _rx(r"\bpodcasts?\b", r"\bepisodes?\b", r"\bepisodios?\b", r"\bnovo ep\b")),
    ("Vaga de emprego", _rx(
        r"\bvagas? de emprego\b", r"\bestamos contratando\b", r"\bcarteira assinada\b",
        r"\bwe(?:'re| are) hiring\b", r"\bjob openings?\b", r"\bjoin our team\b",
        r"\bnous recrutons\b", r"\bon recrute\b", r"\boffre d'emploi\b",
        r"\btrabaja con nosotros\b", r"\bofertas? de empleo\b")),
    ("Webinar para agência/B2B", _rx(
        r"\bscale your (?:agency|business to)\b", r"\bagency owners?\b",
        r"\bgrow your agency\b", r"\bb2b\b", r"\bsaas\b", r"\bbook a (?:strategy )?call\b",
        r"\bfor (?:agencies|coaches and consultants)\b", r"\bpara agencias\b")),
    ("Anúncio da própria plataforma", _rx(
        r"\bcrie sua conta (?:gratuita|gratis)\b", r"\bcomece a vender\b",
        r"\b(?:na|da) (?:hotmart|kiwify|eduzz|monetizze)\b", r"\bsell your (?:digital )?products\b",
        r"\bstart selling\b", r"\bcrea tu cuenta gratis\b")),
]
# renda extra / marketing: entra, mas com ebook_score baixo e aviso (fora do foco do usuário)
MONEY = _rx(
    r"\bganhar dinheiro\b", r"\brenda extra\b", r"\brenda online\b", r"\bmake money\b",
    r"\bganar dinero\b", r"\bgagner de l'?argent\b", r"\btraders?\b", r"\btrading\b",
    r"\bday ?trade\b", r"\bcripto\w*\b", r"\bcrypto\w*\b", r"\bbitcoin\b", r"\bforex\b",
    r"\bafiliad[oa]s?\b", r"\baffiliates?\b", r"\bmarketing digital\b", r"\bagencia\b",
    r"\bdropshipping\b", r"\btrafego pago\b", r"\bpassive income\b", r"\bside hustle\b",
)
# entrega cara de escrever: aula gravada, mentoria, assinatura, software
HEAVY = _rx(
    r"\bvideo ?aulas?\b", r"\baulas gravadas\b", r"\bvideo lessons?\b", r"\bmodulos\b",
    r"\bmentoria\b", r"\bmentorship\b", r"\bcoaching\b", r"\bmentorat\b",
    r"\bassinatura\b", r"\bsubscription\b", r"\babonnement\b", r"\bsuscripcion\b",
    r"\bmensalidade\b", r"\bsoftware\b", r"\bplugin\b", r"\bextensao\b",
)
# tema que pede credencial médica (remédio, injeção, doença crônica)
MEDICAL = _rx(
    r"\binsulina\b", r"\binsulin\b", r"\bglp-?1\b", r"\bmounjaro\b", r"\bozempic\b",
    r"\binje(?:cao|ction|ccion)\b", r"\bquimioterapia\b", r"\bcancer\b",
    r"\bdiabetes tipo 1\b",
)
MEDICAL_NICHES = {"diabetes_glicemia", "cardio", "prostata", "glp1_canetas"}

# plataformas de infoproduto (nome na tela, pedaços do host/texto)
PLATFORMS: list[tuple[str, tuple[str, ...]]] = [
    ("Hotmart", ("hotmart",)),
    ("Kiwify", ("kiwify",)),
    ("Eduzz", ("eduzz",)),
    ("Monetizze", ("monetizze",)),
    ("Braip", ("braip",)),
    ("Cakto", ("cakto",)),
    ("PerfectPay", ("perfectpay", "perfect pay")),
    ("ClickBank", ("clickbank", "hop.clickbank")),
    ("Digistore24", ("digistore24", "digistore")),
    ("BuyGoods", ("buygoods",)),
    ("Samcart", ("samcart",)),
    ("ThriveCart", ("thrivecart",)),
    ("Gumroad", ("gumroad",)),
    ("Systeme.io", ("systeme.io",)),
    ("Kajabi", ("kajabi",)),
    ("Teachable", ("teachable",)),
    ("Payhip", ("payhip",)),
    ("Stan Store", ("stan.store", "stan store")),
    ("Podia", ("podia",)),
]
# também vendem suplemento físico: plataforma sozinha não diz que é digital
MIXED_PLATFORMS = {"ClickBank", "Digistore24", "BuyGoods"}

# ângulo que vira ebook: truque, receita ou ritual caseiro
ANGLE_TEXT = _rx(
    r"\b\d{1,3}[- ]?(?:second|sec|segundos?|secondes?)[- ](?:trick|ritual|hack|truque|truco"
    r"|astuce|rituel)\b",
    r"\b(?:trick|ritual|truque|truco|astuce|rituel) (?:de |of )?\d{1,3} (?:seconds?|segundos?"
    r"|secondes?)\b",
    r"\b(?:pink|himalayan) salt (?:trick|recipe|ritual)\b", r"\bsalt trick\b",
    r"\b(?:gelatin|jello|coffee|banana|lemon|cinnamon) (?:trick|hack|recipe|ritual)\b",
    r"\btruque (?:da|do|de) (?:gelatina|sal|cafe|banana|limao|canela|vinagre|agua|cha)\b",
    r"\btruque caseiro\b", r"\breceita caseira\b", r"\breceitinha\b",
    r"\britual (?:matinal|noturno|da manha|japones|tibetano)\b", r"\bmorning ritual\b",
    r"\bastuce (?:du sel rose|de grand-?mere|maison)\b", r"\bremede de grand-?mere\b",
    r"\brecette maison\b", r"\btruco (?:casero|de la gelatina|del cafe)\b", r"\breceta casera\b",
    r"\bremedio casero\b", r"\bsal rosa\b", r"\bsel rose\b", r"\bpink salt\b",
)
# pedaços de conceito (`creative_sensitive.concepts`) que indicam truque/receita/ritual
ANGLE_CONCEPTS = (
    "ritual", "desafio", "receita", "truque", "gelatina", "sal_rosa", "cha_de", "agua_com",
    "banana_com", "vinagre", "dieta_", "jejum", "okinawa", "tibetan", "purple_peel", "second",
)
ANGLE_WEAK_CONCEPTS = ("truques_receitas:protocolo",)
ANGLE_HOOKS = {"receita_caseira"}  # ruidoso ("sem receita"): só ajuda, não decide

# preço: "R$ 27,90", "$17", "€ 19", "19,90 €", "US$ 37"
_PRICE_BEFORE = re.compile(r"(R\$|US\$|USD|\$|€|£)\s?(\d{1,5}(?:[.,]\d{3})*(?:[.,]\d{1,2})?)")
_PRICE_AFTER = re.compile(r"(\d{1,5}(?:[.,]\d{1,2})?)\s?(€|eur(?:os?)?\b|reais\b|dolares\b)", re.I)
_CURRENCY = {"r$": "BRL", "us$": "USD", "usd": "USD", "$": "USD", "€": "EUR", "£": "GBP",
             "eur": "EUR", "euro": "EUR", "euros": "EUR", "reais": "BRL", "dolares": "USD"}
# teto de preço "baixo" por moeda (≈ US$ 30 / R$ 100 / 30 €)
LOW_PRICE = {"USD": 30, "BRL": 100, "EUR": 30, "GBP": 25}


# ------------------------------------------------------------------ auxiliares


def _get(m: Mapping[str, Any] | None, key: str) -> Any:
    return m.get(key) if m is not None else None


def _num(raw: str) -> float | None:
    """'27,90' -> 27.9; '1.997' -> 1997; '19.99' -> 19.99; '1,299.00' -> 1299."""
    s = raw.strip()
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".") if s.rfind(",") > s.rfind(".") else s.replace(
            ",", ""
        )
    elif "," in s:
        inteiro, _, dec = s.rpartition(",")
        s = f"{inteiro.replace(',', '')}.{dec}" if len(dec) <= 2 else s.replace(",", "")
    elif "." in s:
        inteiro, _, dec = s.rpartition(".")
        s = f"{inteiro.replace('.', '')}.{dec}" if len(dec) <= 2 else s.replace(".", "")
    try:
        return float(s)
    except ValueError:
        return None


def find_price(text: str) -> tuple[float, str] | None:
    """Menor preço citado no texto ("de R$ 197 por R$ 27" -> 27 BRL). None se não houver."""
    achados: list[tuple[float, str]] = []
    for m in _PRICE_BEFORE.finditer(text):
        valor = _num(m.group(2))
        moeda = _CURRENCY.get(m.group(1).lower())
        if valor is not None and moeda:
            achados.append((valor, moeda))
    for m in _PRICE_AFTER.finditer(text):
        valor = _num(m.group(1))
        moeda = _CURRENCY.get(m.group(2).lower())
        if valor is not None and moeda:
            achados.append((valor, moeda))
    achados = [(v, c) for v, c in achados if 1 <= v <= 5000]
    return min(achados) if achados else None


def _host(url: str | None) -> str:
    if not url:
        return ""
    try:
        return (urlsplit(url if "//" in url else f"//{url}").hostname or "").lower()
    except ValueError:
        return ""


def find_platform(*textos: str | None) -> str | None:
    """Primeira plataforma de infoproduto citada (host, nome na página ou checkout)."""
    for t in textos:
        alvo = (t or "").lower()
        if not alvo:
            continue
        for nome, pedacos in PLATFORMS:
            if any(p in alvo for p in pedacos):
                return nome
    return None


_LANG_WORDS = {
    "pt": {
        "voce", "para", "com", "nao", "seu", "sua", "mais", "como", "uma", "dias", "agora",
        "do", "da", "em", "sem", "voces", "hoje", "receitas",
    },
    "en": {"you", "your", "the", "and", "with", "this", "for", "now", "get", "days", "how"},
    "es": {
        "usted", "tu", "para", "con", "los", "las", "mas", "como", "una", "dias", "ahora",
        "el", "del", "y", "sin", "este", "esta", "muy", "tus", "hoy", "recetas",
    },
    "fr": {
        "vous", "votre", "les", "des", "avec", "pour", "est", "une", "jours", "sans",
        "le", "et", "du", "au", "vos", "recettes",
    },
}


def guess_lang(folded: str) -> str | None:
    """Língua pelo vocabulário mais comum (só pt, en, es, fr). None se não der para saber."""
    palavras = re.findall(r"[a-z]+", folded)
    if not palavras:
        return None
    contagem = {lang: sum(1 for p in palavras if p in vocab) for lang, vocab in _LANG_WORDS.items()}
    lang, n = max(contagem.items(), key=lambda kv: kv[1])
    return lang if n >= 2 else None


def _trecho(original: str, m: re.Match[str]) -> str:
    """O pedaço casado, no texto original (com acento), sem espaços sobrando."""
    return " ".join(original[m.start() : m.end()].split())


def _low_price(price: float | None, currency: str | None) -> bool | None:
    """True = preço baixo, False = alto (mais que o dobro do teto), None = não dá para dizer."""
    if price is None or not currency or currency not in LOW_PRICE:
        return None
    teto = LOW_PRICE[currency]
    if price <= teto:
        return True
    return False if price > 2 * teto else None


def _fmt_price(price: float, currency: str | None) -> str:
    simbolo = {"BRL": "R$ ", "USD": "US$ ", "EUR": "€ ", "GBP": "£ "}.get(currency or "", "")
    valor = f"{price:.2f}".removesuffix(".00")
    if currency == "BRL":
        valor = valor.replace(".", ",")
    return f"{simbolo}{valor}"


# ------------------------------------------------------------------ pontuação

FORCE_POINTS = {3: 45, 2: 30, 1: 15}
# conteúdo específico ganha do "ebook" genérico ("ebook de receitas" -> receita)
SPECIFIC = ("receita", "desafio", "protocolo", "plano", "planilha", "guia")
FORMAT_ORDER = (*SPECIFIC, "ebook", "audio", "curso", "app", "comunidade", "outro")
# facilidade de virar ebook por formato (antes de preço, entrega e tema)
EBOOK_BASE = {
    "ebook": 82, "receita": 85, "guia": 80, "protocolo": 78, "desafio": 78, "plano": 78,
    "planilha": 72, "outro": 62, "curso": 40, "audio": 40, "app": 25, "comunidade": 30,
}
ANGLE_BASE = 72
MONEY_CAP = 25


def _formats(ad: str, ad_orig: str, lp: str, lp_orig: str) -> dict[str, tuple[int, str, str]]:
    """Formato -> (força, trecho, onde) do melhor sinal de cada formato."""
    achados: dict[str, tuple[int, str, str]] = {}
    for fmt, forca, rx in FORMAT_RULES:
        for onde, texto, orig in (("anuncio", ad, ad_orig), ("pagina", lp, lp_orig)):
            m = rx.search(texto)
            if m is None:
                continue
            atual = achados.get(fmt)
            if atual is None or forca > atual[0]:
                achados[fmt] = (forca, _trecho(orig, m), onde)
            break  # o anúncio vale mais que a página
    return achados


def _main_format(achados: dict[str, tuple[int, str, str]]) -> str:
    def chave(fmt: str) -> tuple[bool, int, int]:
        forca = achados[fmt][0]
        return (fmt in SPECIFIC and forca >= 2, forca, -FORMAT_ORDER.index(fmt))

    return max(achados, key=chave)


def _clamp(v: float) -> float:
    return round(max(0.0, min(100.0, v)), 1)


def _ebook_score(
    base: float, *, texto: str, sensitive: Mapping[str, Any] | None,
    price: float | None, currency: str | None, use_price: bool, signals: list[str],
) -> float:
    nota = float(base)
    if use_price:
        baixo = _low_price(price, currency)
        if baixo is True and price is not None:
            nota += 10
            signals.append(f"Preço baixo: {_fmt_price(price, currency)}")
        elif baixo is False and price is not None:
            nota -= 15
            signals.append(f"Preço alto: {_fmt_price(price, currency)}")
    pesados = list(dict.fromkeys(m.group(0) for m in HEAVY.finditer(texto)))
    if pesados:
        nota -= min(30, 15 * len(pesados))
        signals.append(f"Entrega mais difícil de copiar: '{pesados[0]}'")
    nicho = _get(sensitive, "primary_niche")
    if MEDICAL.search(texto) or nicho in MEDICAL_NICHES:
        nota -= 10
        signals.append("Tema pede cuidado médico")
    if MONEY.search(texto):
        nota = min(nota, MONEY_CAP)
        signals.append("Aviso: tema de renda extra ou marketing, fora do foco")
    return _clamp(nota)


def _angle(
    ad: str, ad_orig: str, lp: str, lp_orig: str, sensitive: Mapping[str, Any] | None
) -> tuple[float, str, list[str]] | None:
    """(certeza, formato, sinais) do ângulo que vira ebook, ou None."""
    if sensitive is None or _get(sensitive, "status") != "sensivel":
        return None
    pontos = 0
    sinais: list[str] = []
    pistas: list[str] = []
    conceitos = [str(c) for c in _get(sensitive, "concepts") or []]
    fortes = [
        c for c in conceitos
        if any(p in c for p in ANGLE_CONCEPTS) and not any(w in c for w in ANGLE_WEAK_CONCEPTS)
    ]
    if fortes:
        pontos += 50
        nome = fortes[0].rsplit(":", 1)[-1].replace("_", " ")
        sinais.append(f"Ângulo de truque/receita: '{nome}'")
        pistas.extend(fortes)
    elif any(w in c for c in conceitos for w in ANGLE_WEAK_CONCEPTS):
        pontos += 20
        sinais.append("Fala em protocolo de emagrecimento")
        pistas.append("protocolo")
    for texto, orig in ((ad, ad_orig), (lp, lp_orig)):
        m = ANGLE_TEXT.search(texto)
        if m is not None:
            pontos += 50
            sinais.append(f"Fala em '{_trecho(orig, m)}'")
            pistas.append(m.group(0))
            break
    if ANGLE_HOOKS & {str(h) for h in _get(sensitive, "hooks") or []}:
        pontos += 15
        sinais.append("Gancho de receita caseira")
    if pontos < MIN_ANGULO:
        return None
    junto = " ".join(pistas)
    if "desafio" in junto or "challenge" in junto or "defi" in junto:
        fmt = "desafio"
    elif any(p in junto for p in ("ritual", "rituel", "protocolo", "jejum")):
        fmt = "protocolo"
    else:
        fmt = "receita"
    return float(min(100, pontos)), fmt, sinais


# ------------------------------------------------------------------ classificador


def _as_float(v: Any) -> float | None:
    if v is None:
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def classify_digital(
    *,
    title: str | None,
    body: str | None,
    link_url: str | None,
    landing: Mapping[str, Any] | None,
    sensitive: Mapping[str, Any] | None,
    language: str | None,
) -> DigitalResult | None:
    """Diz se o criativo vende produto digital (`digital`) ou tem ângulo que vira ebook
    (`angulo`). None quando não é nenhum dos dois ou quando cai num falso positivo conhecido.

    `landing`: campos da página de venda (`title`, `text_excerpt`, `info_platform`, `checkout`,
    `price`, `currency`, `final_url`, `first_url`, `funnel_type`). `sensitive`: campos da
    classificação sensível (`status`, `primary_niche`, `concepts`, `hooks`, `funnel_type`).
    """
    ad_orig = _sem_urls(" \n ".join(t for t in (title, body) if t))
    lp_orig = _sem_urls(
        " \n ".join(t for t in (_get(landing, "title"), _get(landing, "text_excerpt")) if t)
    )
    ad, lp = fold(ad_orig), fold(lp_orig)
    tudo = f"{ad}\n{lp}"
    link = fold(link_url)
    for _motivo, rx in HARD_NO:
        if rx.search(ad) or rx.search(link) or rx.search(fold(_get(landing, "title"))):
            return None

    # preço: o da página de venda; senão o citado no anúncio; senão o da página
    price = _as_float(_get(landing, "price"))
    if price is not None and not 0 < price <= 20000:
        price = None  # preço lido errado na página (milhar como decimal)
    currency = _get(landing, "currency") if price is not None else None
    if price is None:
        achado = find_price(ad_orig) or find_price(lp_orig)
        if achado is not None:
            price, currency = achado
    lang = (language or "").lower() or guess_lang(ad) or guess_lang(lp)

    platform = find_platform(
        _host(link_url), _host(_get(landing, "final_url")), _host(_get(landing, "first_url")),
        _get(landing, "info_platform"), _get(landing, "checkout"),
    )

    # ---- produto digital
    sinais: list[str] = []
    achados = _formats(ad, ad_orig, lp, lp_orig)
    fisico = list(dict.fromkeys(m.group(0) for m in PHYSICAL.finditer(tudo)))
    pontos = 0.0
    if achados:
        principal = _main_format(achados)
        forca, trecho, onde = achados[principal]
        # palavra só na página de venda pesa menos (menu, rodapé, blog da loja)
        pontos += FORCE_POINTS[forca] - (10 if onde == "pagina" else 0)
        sinais.append(f"Fala em '{trecho}'" + (" na página de venda" if onde == "pagina" else ""))
        pontos += min(10, 5 * (len(achados) - 1))
        if any(o == "anuncio" for _f, _t, o in achados.values()) and any(
            o == "pagina" for _f, _t, o in achados.values()
        ):
            pontos += 10
    else:
        principal = "outro"
    if platform is not None:
        if platform in MIXED_PLATFORMS:
            pontos += 12
            sinais.append(f"Checkout na {platform} (também vende físico)")
        else:
            pontos += 30
            sinais.append(f"Checkout na {platform}")
    funil = _get(landing, "funnel_type") or _get(sensitive, "funnel_type")
    if funil == "infoproduto":
        pontos += 15
        sinais.append("Página de venda de infoproduto")
    entrega = DELIVERY.search(ad) or DELIVERY.search(lp)
    if entrega is not None:
        pontos += 20
        orig = ad_orig if DELIVERY.search(ad) else lp_orig
        sinais.append(f"Fala em '{_trecho(orig, entrega)}'")
    if _low_price(price, currency) is True:
        pontos += 5
    brinde = GIFT.search(ad) or GIFT.search(lp)
    if fisico:
        pontos -= min(40, 20 * len(fisico))
        if brinde is not None:
            pontos -= 25
    # sem palavra de formato (ou só palavra fraca: app, método, comunidade, masterclass) só vale
    # plataforma de infoproduto pura, e nunca com frasco/cápsula
    forte = any(f >= 2 for f, _t, _o in achados.values())
    sem_formato = not forte and (
        platform is None or platform in MIXED_PLATFORMS or bool(fisico)
    )

    if pontos >= MIN_DIGITAL and not sem_formato:
        if fisico:
            sinais.append(f"Cita produto físico: '{fisico[0]}'")
        base = EBOOK_BASE.get(principal, 60)
        ebook = _ebook_score(
            base, texto=tudo, sensitive=sensitive, price=price, currency=currency,
            use_price=True, signals=sinais,
        )
        return DigitalResult(
            origin=ORIGIN_DIGITAL, format=principal, score=_clamp(pontos), ebook_score=ebook,
            lang=lang or None, platform=platform, price=price, currency=currency,
            signals=list(dict.fromkeys(sinais)),
        )

    # ---- ângulo que vira ebook
    angulo = _angle(ad, ad_orig, lp, lp_orig, sensitive)
    if angulo is None:
        return None
    certeza, fmt, sinais_angulo = angulo
    if brinde is not None and fisico and achados:
        sinais_angulo.append("Ebook só de brinde do produto físico")
    ebook = _ebook_score(
        ANGLE_BASE, texto=tudo, sensitive=sensitive, price=price, currency=currency,
        use_price=False, signals=sinais_angulo,
    )
    return DigitalResult(
        origin=ORIGIN_ANGULO, format=fmt, score=_clamp(certeza), ebook_score=ebook,
        lang=lang or None, platform=platform, price=price, currency=currency,
        signals=list(dict.fromkeys(sinais_angulo)),
    )
