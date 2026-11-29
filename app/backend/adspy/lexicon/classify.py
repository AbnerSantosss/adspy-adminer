"""Classificação de nicho sensível por regra (plano v5, N1, §2.3).

`classify_sensitive(fields, lexicon, cfg, *, lang)` casa cada campo do criativo com o léxico e
devolve um `SensitiveResult`. Função pura: quem chama monta os campos e grava o resultado
(`adspy.lexicon.tasks`).

- Campos: `ad` (texto e título do anúncio), `link_description`, `page_name`, `page_category`,
  `ocr` (texto lido na imagem), `landing` (título e trecho da página de venda) e `domain`
  (domínio e caminho do link, com os separadores virando espaço). Ausente = None.
- Nota por nicho: `1 − ∏(1 − peso_termo × peso_campo)` sobre os acertos positivos, contando
  cada conceito uma vez por nicho (no campo de maior peso; termo sem conceito conta como
  conceito próprio): a mesma palavra no anúncio, na página e no domínio não vira três sinais.
  Emoji só soma: sozinho não pontua. Cada negativo do nicho (termo distinto, em qualquer campo)
  tira `negative_penalty`. O resultado fica entre 0 e 1. Negativo que só aparece na página de
  venda, no domínio ou na categoria não desconta de nicho bem sustentado
  (`page_negative_exempt`, N2).
- Sustentação (N1b, `sustains`): nicho que passa de `min_score` sem o sinal mínimo (um conceito
  forte, ou dois que não sejam fracos; o anunciante falando do nicho, ou a página de venda com
  sinal de sobra; mais de um conceito quando o anúncio é longo, salvo conceito forte na
  abertura do anúncio ou no texto do link, `lead_niches`, N2) fica logo abaixo de `min_score`,
  como duvidoso.
- Status pela melhor nota: `sensivel` ≥ `min_score`; `duvidoso` de `ai_low` até `min_score`;
  `fora` abaixo de `ai_low`.
- `niches`: todos os nichos ≥ `min_score` (só o melhor quando duvidoso; vazio quando fora).
  `subniches`: os subnichos dos nichos que ficaram (a mesma conta, só com os termos de cada
  subnicho); `primary_*` = o nicho de maior nota e o subnicho de maior nota dentro dele (o
  `primary_niche` também sai quando o status é fora, para o OCR e a IA saberem o que conferir).
  Com mais de um nicho sensível, o principal é o de maior nota só no corpo do anúncio
  (`BODY_FIELDS`, sem os termos fracos), e a nota geral desempata (N1b): "Super Testo Pro" no
  texto com "seca barriga" no link fica em desempenho masculino. Depois do corpo, nicho com
  conceito forte passa na frente de nicho só com sinais médios, e a mesma regra desempata os
  duvidosos que ficaram com a mesma nota (N2).
- Dimensões gerais (formato, gancho, oferta, público), ingredientes e conceitos vêm dos acertos
  de qualquer campo. `obfuscated` quando um disfarce virou palavra do léxico ("3magr3cer").
- `matched`: os acertos (termo, campo, peso, tipo, dimensão, nicho, chave) para o "por que caiu
  aqui", os de maior contribuição primeiro.
- Número colado na unidade de peso ("perdi 12kg", "-8kilos", "20lbs") é separado antes de
  casar, para "kg em", "kg a menos" e "lbs lost" valerem; o número entre a palavra e a unidade
  sai ("perdeu 15 quilos" vira "perdeu quilos", "dropped 3 dress sizes" vira "dropped dress
  sizes"), para os verbos conjugados do léxico casarem.
- `ad_scores`: as notas só com o que o anunciante escreveu ou mostrou (`ad`,
  `link_description`, `ocr`), e `ad_chars`, o tamanho desse texto, para a bandeira
  `desvio_pagina` (`adspy.lexicon.risk`).
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Collection, Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any

from adspy.lexicon.match import Hit, Lexicon, match_text

FIELDS = ("ad", "link_description", "page_name", "page_category", "ocr", "landing", "domain")
AD_FIELDS = frozenset({"ad", "link_description", "ocr"})
# o que o próprio anunciante escreveu, mostrou ou pôs no nome da página (N1b: sustentação)
OWN_FIELDS = AD_FIELDS | {"page_name"}
# o texto do anúncio (título, corpo e o que a imagem diz), que decide o nicho principal entre
# vários sensíveis (N1b)
BODY_FIELDS = frozenset({"ad", "ocr"})

# Tipos de termo para a sustentação do nicho (N1b): forte, remédio e produto dizem o nicho
# sozinhos; médio e truque precisam de outro sinal; baixo, ingrediente e emoji só somam.
STRONG_KINDS = frozenset({"forte", "remedio", "produto"})
WEAK_KINDS = frozenset({"baixo", "ingrediente", "emoji"})
# texto do anúncio (sem os campos `{{...}}` de catálogo) a partir do qual o silêncio do
# anunciante sobre o nicho pesa contra a página de venda
PAGE_ONLY_MIN_CHARS = 40
# conceitos fortes distintos com que a página de venda decide sozinha, mesmo atrás de anúncio
# de outro assunto (isca: receita de bolo levando para página de disfunção erétil)
PAGE_ONLY_STRONG = 3
# conceitos fortes distintos a partir dos quais a palavra negativa que só aparece na página de
# venda, no domínio ou na categoria pode deixar de descontar do nicho (N2)
PAGE_NEGATIVE_STRONG = 2
# palavras iniciais do texto do anúncio que contam como abertura: conceito forte ali diz do que
# o anúncio trata, mesmo sendo o único sinal de um texto longo (N2). Medido na amostra: a
# esteira que cita "bajar de peso" lá pela 40ª palavra não pode passar
LEAD_WORDS = 30
# texto do anúncio a partir do qual um sinal só (uma menção de passagem: esteira que "ajuda a
# bajar de peso", advogado que fala da "impotência" do cliente) não basta para sensível
LONE_CONCEPT_MAX_CHARS = 600
_PLACEHOLDER = re.compile(r"\{\{[^{}]*\}\}")

DEFAULT_CFG: dict[str, Any] = {
    "min_score": 0.7,
    "ai_low": 0.35,
    "ocr_band": [0.2, 0.7],
    "field_weights": {
        "ad": 1.0, "link_description": 0.9, "page_name": 0.8, "ocr": 0.8, "landing": 0.7,
        "domain": 0.6, "page_category": 0.5,
    },
    "negative_penalty": 0.5,
}

SENSIVEL = "sensivel"
DUVIDOSO = "duvidoso"
FORA = "fora"

MAX_MATCHED = 60  # acertos guardados em `matched` (o resto não muda nada na tela)

# "12kg" -> "12 kg" (o normalizador só mexe em palavra com 3 letras ou mais)
_UNIDADE_PESO = re.compile(
    r"(?<=\d)(?=(?:kgs?|kilos?|quilos?|lbs?|pounds?)\b)", re.IGNORECASE
)
# "perdeu 15 quilos" -> "perdeu quilos", "dropped 3 dress sizes" -> "dropped dress sizes" (N1b): o
# número entre a palavra e a unidade sai, para o verbo conjugado do léxico casar; "kg em",
# "kg a menos" e "lbs lost" continuam casando (o número antes da unidade é que some)
_NUMERO_UNIDADE = re.compile(
    r"(?<=[^\W\d_])\s+[-+]?\d+(?:[.,]\d+)?\s*"
    r"(?=(?:kgs?|kilos?|quilos?|lbs?|pounds?|libras?|(?:dress\s+)?sizes?|tallas?|manequins?)\b)",
    re.IGNORECASE,
)

# dimensão do léxico -> lista do resultado
_DIM_LIST = {
    "formato": "formats",
    "gancho": "hooks",
    "oferta": "offer_flags",
    "publico": "audience",
}


@dataclass
class SensitiveResult:
    """Resultado da classificação de um criativo (as colunas de `creative_sensitive`)."""

    niches: list[str] = field(default_factory=list)
    subniches: list[str] = field(default_factory=list)
    primary_niche: str | None = None
    primary_subniche: str | None = None
    score: float = 0.0
    scores: dict[str, float] = field(default_factory=dict)
    status: str = FORA
    formats: list[str] = field(default_factory=list)
    ingredients: list[str] = field(default_factory=list)
    concepts: list[str] = field(default_factory=list)
    hooks: list[str] = field(default_factory=list)
    offer_flags: list[str] = field(default_factory=list)
    audience: list[str] = field(default_factory=list)
    obfuscated: bool = False
    matched: list[dict[str, Any]] = field(default_factory=list)
    # fora das colunas: usados pelo funil, pelas bandeiras e pela contagem de uso dos termos
    hits: list[Hit] = field(default_factory=list)
    ad_scores: dict[str, float] = field(default_factory=dict)
    term_ids: list[int] = field(default_factory=list)
    has_text: bool = False
    ad_chars: int = 0  # tamanho do texto do anunciante (ad + link_description + ocr)

    def row(self) -> dict[str, Any]:
        """As colunas de `creative_sensitive` que a regra preenche (sem funil e bandeiras)."""
        return {
            "niches": list(self.niches),
            "subniches": list(self.subniches),
            "primary_niche": self.primary_niche,
            "primary_subniche": self.primary_subniche,
            "score": self.score,
            "scores": dict(self.scores),
            "status": self.status,
            "formats": list(self.formats),
            "ingredients": list(self.ingredients),
            "concepts": list(self.concepts),
            "hooks": list(self.hooks),
            "offer_flags": list(self.offer_flags),
            "audience": list(self.audience),
            "obfuscated": self.obfuscated,
            "matched": list(self.matched),
        }


def merged_cfg(cfg: Mapping[str, Any] | None) -> dict[str, Any]:
    """Configuração com os padrões nos campos que faltam (pesos de campo somados, não trocados)."""
    out = {**DEFAULT_CFG, **(cfg or {})}
    out["field_weights"] = {
        **DEFAULT_CFG["field_weights"], **((cfg or {}).get("field_weights") or {})
    }
    return out


def status_for(score: float, cfg: Mapping[str, Any]) -> str:
    """Status de uma nota (`sensivel` / `duvidoso` / `fora`)."""
    if score >= float(cfg["min_score"]):
        return SENSIVEL
    if score >= float(cfg["ai_low"]):
        return DUVIDOSO
    return FORA


def _combine(weights: Iterable[float]) -> float:
    resto = 1.0
    for w in weights:
        resto *= 1.0 - max(0.0, min(1.0, w))
    return 1.0 - resto


def _round(x: float) -> float:
    return round(max(0.0, min(1.0, x)), 4)


def niche_scores(
    hits: Iterable[Hit],
    field_weights: Mapping[str, float],
    penalty: float,
    *,
    only_fields: frozenset[str] | None = None,
    sem_negativo_da_pagina: Collection[str] = (),
) -> tuple[dict[str, float], dict[str, dict[str, float]], dict[str, int]]:
    """(nota por nicho, nota por subnicho dentro de cada nicho, quantos acertos positivos).

    Cada conceito conta uma vez por nicho, no campo em que pesa mais: o mesmo "size" no anúncio,
    na página de venda e no domínio é um sinal só, não três (N1b).
    Só entram nichos com algum acerto positivo que pontua (emoji sozinho não pontua).

    `sem_negativo_da_pagina` (de `page_negative_exempt`): nichos em que a palavra negativa que só
    aparece na página de venda, no domínio ou na categoria da página não desconta (N2)."""
    melhor: dict[tuple[str, str], tuple[float, str | None, str]] = {}
    negativos: dict[str, set[str]] = {}
    for h in hits:
        if h.dimension != "nicho" or not h.niche:
            continue
        if only_fields is not None and h.field not in only_fields:
            continue
        if h.kind == "negativo":
            if h.field not in OWN_FIELDS and h.niche in sem_negativo_da_pagina:
                continue
            negativos.setdefault(h.niche, set()).add(h.term)
            continue
        w = h.weight * float(field_weights.get(h.field, 1.0))
        chave = (h.niche, h.concept or h.term)
        atual = melhor.get(chave)
        if atual is None or w > atual[0]:
            melhor[chave] = (w, h.key, h.kind)
    por_nicho: dict[str, list[tuple[float, str | None, str]]] = {}
    for (niche, _conceito), item in melhor.items():
        por_nicho.setdefault(niche, []).append(item)
    scores: dict[str, float] = {}
    subs: dict[str, dict[str, float]] = {}
    contagem: dict[str, int] = {}
    for niche, itens in por_nicho.items():
        if all(kind == "emoji" for _w, _k, kind in itens):
            continue
        base = _combine(w for w, _k, _kind in itens)
        scores[niche] = _round(base - penalty * len(negativos.get(niche, ())))
        contagem[niche] = len(itens)
        por_chave: dict[str, list[float]] = {}
        for w, key, kind in itens:
            if key and kind != "emoji":
                por_chave.setdefault(key, []).append(w)
        subs[niche] = {k: _round(_combine(ws)) for k, ws in por_chave.items()}
    return scores, subs, contagem


def _matched(hits: list[Hit], field_weights: Mapping[str, float]) -> list[dict[str, Any]]:
    def ordem(h: Hit) -> tuple[int, float]:
        grupo = 0 if h.dimension == "nicho" and h.kind != "negativo" else (
            1 if h.dimension == "nicho" else 2
        )
        return (grupo, -h.weight * float(field_weights.get(h.field, 1.0)))

    out: list[dict[str, Any]] = []
    for h in sorted(hits, key=ordem)[:MAX_MATCHED]:
        item: dict[str, Any] = {
            "term": h.display or h.term,
            "field": h.field,
            "weight": round(h.weight, 3),
            "kind": h.kind,
            "dimension": h.dimension,
            "niche": h.niche,
            "key": h.key,
        }
        if h.concept:
            item["concept"] = h.concept
        if h.via_deobfuscation:
            item["via_deobfuscation"] = True
        out.append(item)
    return out


def _pick(
    scores: Mapping[str, float],
    contagem: Mapping[str, int],
    ordem: list[str],
    corpo: Mapping[str, float] | None = None,
    *,
    fortes: Mapping[str, int] | None = None,
) -> str:
    """Nicho principal: a maior nota; com `corpo` (entre nichos sensíveis, ou duvidosos
    empatados na nota), primeiro o que o texto do anúncio sustenta mais; com `fortes`, nicho que
    tem conceito forte passa na frente de nicho montado só com sinais médios (N2: página de
    próstata que também fala de "libido" e "blood flow")."""
    corpo = corpo or {}
    fortes = fortes or {}
    return max(
        scores,
        key=lambda n: (
            corpo.get(n, 0.0),
            fortes.get(n, 0) > 0,
            scores[n],
            contagem.get(n, 0),
            -ordem.index(n),
        ),
    )


def niche_support(hits: Iterable[Hit]) -> dict[str, tuple[int, int, bool]]:
    """Por nicho: (conceitos fortes, conceitos que não são fracos, o anunciante citou o nicho?).

    - "Citou" = algum acerto que não é emoji no anúncio, no texto do link, no OCR ou no nome da
      página (ingrediente conta: "canela" no anúncio e "glicemia" na página de venda andam juntos).
    - Produto que casou em mais de um nicho ("hims": calvície, disfunção e emagrecimento) não diz
      o nicho sozinho: conta como sinal médio em cada um.
    """
    hits = list(hits)  # percorrido duas vezes: um gerador ficaria vazio na segunda
    nichos_do_produto: dict[str, set[str]] = {}
    for h in hits:
        if h.dimension == "nicho" and h.niche and h.kind == "produto":
            nichos_do_produto.setdefault(h.term, set()).add(h.niche)
    fortes: dict[str, set[str]] = {}
    nao_fracos: dict[str, set[str]] = {}
    proprio: set[str] = set()
    for h in hits:
        if h.dimension != "nicho" or not h.niche or h.kind in ("negativo", "emoji"):
            continue
        conceito = h.concept or h.term
        multi = h.kind == "produto" and len(nichos_do_produto.get(h.term, ())) > 1
        if h.kind in STRONG_KINDS and not multi:
            fortes.setdefault(h.niche, set()).add(conceito)
        if h.kind not in WEAK_KINDS:
            nao_fracos.setdefault(h.niche, set()).add(conceito)
        if h.field in OWN_FIELDS:
            proprio.add(h.niche)
    nichos = set(nao_fracos) | proprio
    return {
        n: (len(fortes.get(n, ())), len(nao_fracos.get(n, ())), n in proprio) for n in nichos
    }


def page_negative_exempt(
    apoio: Mapping[str, tuple[int, int, bool]],
    fortes_proprios: Mapping[str, int],
    ad_chars: int | None = None,
) -> set[str]:
    """Nichos em que o negativo que só aparece na página de venda não desconta (N2).

    Página longa de loja sempre cita "maquiagem", "secador", "barber" ou "gestante" em algum
    canto; o negativo existe para desfazer homônimo ("potência do motor"), e esse caso aparece
    no texto do próprio anunciante. Vale para nicho com `PAGE_NEGATIVE_STRONG` conceitos fortes
    ou mais, quando o anunciante também cita um deles, quando o anúncio não tem texto próprio
    (`PAGE_ONLY_MIN_CHARS`) ou quando a página tem `PAGE_ONLY_STRONG` conceitos fortes: a mesma
    medida com que a página decide sozinha em `sustains`."""
    livres: set[str] = set()
    for nicho, (fortes, _nao_fracos, _proprio) in apoio.items():
        if fortes < PAGE_NEGATIVE_STRONG:
            continue
        if (
            fortes >= PAGE_ONLY_STRONG
            or fortes_proprios.get(nicho, 0) > 0
            or ad_chars is None
            or ad_chars < PAGE_ONLY_MIN_CHARS
        ):
            livres.add(nicho)
    return livres


def lead_niches(hits: Iterable[Hit]) -> set[str]:
    """Nichos com conceito forte na abertura do anúncio (`LEAD_WORDS` primeiras palavras do
    campo `ad`) ou no texto do link: é disso que o anúncio trata, não menção de passagem (N2)."""
    return {
        h.niche
        for h in hits
        if h.dimension == "nicho" and h.niche and h.kind in STRONG_KINDS
        and (h.field == "link_description" or (h.field == "ad" and 0 <= h.pos < LEAD_WORDS))
    }


def sustains(
    support: tuple[int, int, bool] | None, ad_chars: int | None = None, *, abre: bool = False
) -> bool:
    """O nicho pode passar de duvidoso? (N1b, medido na amostra rotulada da base real)

    - precisa de um conceito forte (forte, remédio, produto de um nicho só) ou de dois sinais
      distintos que não sejam fracos: "size" ou "testosterona" sozinhos, com 🔥 ou com
      ingredientes, não bastam;
    - um sinal só (ingredientes não contam), num anúncio de `LONE_CONCEPT_MAX_CHARS` letras ou
      mais, é menção de passagem: esteira que "ajuda a bajar de peso", advogado que fala de
      "impotência", pós-graduação de personal com módulo de "emagrecimento". Não vale quando o
      sinal é um conceito forte e o anúncio abre com ele (`abre`, de `lead_niches`, N2);
    - nicho que só aparece na página de venda, no domínio ou na categoria da página precisa de
      dois sinais distintos, e não vale quando o anúncio tem texto próprio
      (`PAGE_ONLY_MIN_CHARS`, sem os campos de catálogo) e não fala do nicho (página de loja com
      vários produtos atrás de anúncio de outro assunto), salvo com `PAGE_ONLY_STRONG` conceitos
      fortes na página: aí é isca, e a bandeira `desvio_pagina` avisa.
    `ad_chars=None` (quem só tem os acertos) não aplica as regras de tamanho."""
    if not support:
        return False
    fortes, nao_fracos, proprio = support
    if fortes == 0 and nao_fracos < 2:
        return False
    if (
        nao_fracos <= 1
        and ad_chars is not None
        and ad_chars >= LONE_CONCEPT_MAX_CHARS
        and not (abre and fortes > 0)
    ):
        return False
    if not proprio:
        if nao_fracos < 2:
            return False
        if (
            ad_chars is not None
            and ad_chars >= PAGE_ONLY_MIN_CHARS
            and fortes < PAGE_ONLY_STRONG
        ):
            return False
    return True


def ad_text_chars(fields: Mapping[str, str | None]) -> int:
    """Tamanho do texto do anunciante (`AD_FIELDS`), sem os campos `{{...}}` de catálogo."""
    return sum(
        len(_PLACEHOLDER.sub("", str(fields.get(n) or "")).strip()) for n in AD_FIELDS
    )


def classify_hits(
    hits: list[Hit],
    cfg: Mapping[str, Any] | None = None,
    *,
    obfuscated: bool = False,
    ad_chars: int | None = None,
) -> SensitiveResult:
    """Classificação a partir de acertos já casados (a parte sem texto de `classify_sensitive`).

    Nicho sem sustentação (`sustains`) fica com a nota limitada logo abaixo de `min_score`:
    vai para duvidoso (e para a IA, quando ligada), não para sensível."""
    c = merged_cfg(cfg)
    fw = c["field_weights"]
    penalty = float(c["negative_penalty"])
    apoio = niche_support(hits)
    fortes = {n: a[0] for n, a in apoio.items()}
    proprios = niche_support(h for h in hits if h.field in OWN_FIELDS)
    livres = page_negative_exempt(apoio, {n: a[0] for n, a in proprios.items()}, ad_chars)
    scores, subs, contagem = niche_scores(hits, fw, penalty, sem_negativo_da_pagina=livres)
    abertura = lead_niches(hits)
    minimo = float(c["min_score"])
    teto = _round(minimo - 0.01)
    for n, s in scores.items():
        if s >= minimo and not sustains(apoio.get(n), ad_chars, abre=n in abertura):
            scores[n] = min(s, teto)
    ad_scores, _s, _c = niche_scores(hits, fw, penalty, only_fields=AD_FIELDS)
    ordem = list(dict.fromkeys(h.niche for h in hits if h.dimension == "nicho" and h.niche))

    res = SensitiveResult(hits=hits, obfuscated=obfuscated)
    res.scores = {n: s for n, s in sorted(scores.items(), key=lambda kv: -kv[1]) if s > 0}
    res.ad_scores = {n: s for n, s in ad_scores.items() if s > 0}
    if res.scores:
        principal = _pick(res.scores, contagem, ordem)
        sensiveis = {n: s for n, s in res.scores.items() if s >= minimo}
        # mais de um nicho sensível: o principal é o que o texto do anúncio sustenta com sinal
        # que não é fraco; a página de venda e o texto do link só decidem quando o anúncio não
        # fala de nenhum (N1b: "Super Testo Pro" com "Seca Barriga" no link). Sem nenhum
        # sensível, a mesma regra desempata os duvidosos que ficaram com a mesma nota (N2: a
        # trava deixa todos em 0,69 e o primeiro da lista ganhava).
        topo = res.scores[principal]
        disputa = sensiveis or {n: s for n, s in res.scores.items() if s == topo}
        if len(disputa) > 1:
            corpo, _s, _c = niche_scores(
                [h for h in hits if h.kind not in WEAK_KINDS], fw, penalty,
                only_fields=BODY_FIELDS,
            )
            principal = _pick(disputa, contagem, ordem, corpo, fortes=fortes)
        res.score = res.scores[principal]
        res.status = status_for(res.score, c)
        res.primary_niche = principal
        if res.status == SENSIVEL:
            res.niches = [n for n, s in res.scores.items() if s >= minimo]
            res.niches.sort(key=lambda n: (n != principal, -res.scores[n]))
        elif res.status == DUVIDOSO:
            res.niches = [principal]
        sub_principal = subs.get(principal) or {}
        if sub_principal:
            res.primary_subniche = max(sub_principal, key=lambda k: sub_principal[k])
        res.subniches = list(
            dict.fromkeys(
                k
                for n in res.niches
                for k, _v in sorted((subs.get(n) or {}).items(), key=lambda kv: -kv[1])
            )
        )

    listas: dict[str, list[str]] = {nome: [] for nome in _DIM_LIST.values()}
    ingredientes: list[str] = []
    conceitos: list[str] = []
    for h in hits:
        nome = _DIM_LIST.get(h.dimension)
        if nome and h.key:
            listas[nome].append(h.key)
        if h.dimension == "nicho" and h.kind == "ingrediente":
            ingredientes.append(h.term)
        if h.concept and h.kind != "negativo":
            conceitos.append(h.concept)
    res.formats = sorted(set(listas["formats"]))
    res.hooks = sorted(set(listas["hooks"]))
    res.offer_flags = sorted(set(listas["offer_flags"]))
    res.audience = sorted(set(listas["audience"]))
    res.ingredients = sorted(set(ingredientes))
    res.concepts = sorted(set(conceitos))
    res.matched = _matched(hits, fw)
    res.term_ids = sorted({h.term_id for h in hits if h.term_id is not None})
    return res


def match_fields(
    fields: Mapping[str, str | None], lexicon: Lexicon, *, lang: str | None = None
) -> tuple[list[Hit], bool, bool]:
    """Casa os campos com o léxico: (acertos, tinha disfarce?, algum campo tinha texto?)."""
    hits: list[Hit] = []
    obf = False
    tem_texto = False
    for nome in FIELDS:
        texto = fields.get(nome)
        if not texto or not str(texto).strip():
            continue
        tem_texto = True
        texto = _NUMERO_UNIDADE.sub(" ", _UNIDADE_PESO.sub(" ", str(texto)))
        achados, disfarce = match_text(texto, lexicon, lang=lang, field=nome)
        hits.extend(achados)
        obf = obf or disfarce
    return hits, obf, tem_texto


def classify_sensitive(
    fields: Mapping[str, str | None],
    lexicon: Lexicon,
    cfg: Mapping[str, Any] | None = None,
    *,
    lang: str | None = None,
) -> SensitiveResult:
    """Classifica os campos de um criativo (ver o topo do módulo)."""
    hits, obf, tem_texto = match_fields(fields, lexicon, lang=lang)
    ad_chars = ad_text_chars(fields)
    res = classify_hits(hits, cfg, obfuscated=obf, ad_chars=ad_chars)
    res.has_text = tem_texto
    res.ad_chars = ad_chars
    return res


def term_hit_counts(results: Iterable[SensitiveResult]) -> Counter[int]:
    """Quantos criativos acertaram cada termo do banco (para `lexicon_terms.hits_7d`)."""
    total: Counter[int] = Counter()
    for r in results:
        total.update(r.term_ids)
    return total
