"""Bandeiras de risco do criativo sensível (plano v5, N1, §2.3; dicionário §8).

`risk_flags(result, funnel, landing, text_norm, lexicon)` lê os acertos da classificação
(`SensitiveResult.hits`) e devolve `{flags, reg_risk, do_not_model, reasons}`.

- As bandeiras de texto saem do que o anunciante escreveu ou mostrou: texto do anúncio,
  `link_description`, texto da imagem (OCR) e nome da página. O texto longo da página de venda
  fica de fora (ele quase sempre tem "cura", "natural" ou "especialista" em algum canto); a
  página entra pelo funil, pelo `cloaker_suspect` e pelo `desvio_pagina`.
- `desvio_pagina`: a página de venda é de um nicho sensível (`landing.sens_niches`, só pelo
  texto da página), com `PAGE_ONLY_STRONG` conceitos fortes do nicho no texto e no domínio da
  página, e o anúncio, com texto suficiente, não fala desse nicho. É a mesma régua com que a
  classificação deixa a página decidir sozinha (`adspy.lexicon.classify.sustains`): isca. Página
  com menos sinal atrás de anúncio de outro assunto é, quase sempre, loja com vários produtos ou
  texto longo que cita o nicho de passagem (N1b: 26% das linhas da base real tinham a bandeira,
  quase todas assim).
- `deepfake_suspeito` não sai de texto: só da IA ou do usuário (`keep`).
- `reg_risk` = o maior entre a regra do v4 (`adspy.scoring.opportunity.reg_risk`, ANVISA) e o
  nível das bandeiras. A regra da ANVISA não é repetida aqui.
- `do_not_model` = alguma bandeira de `DO_NOT_MODEL`. O criativo continua visível; a modelagem
  com IA gera roteiro em conformidade em vez de cópia.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from adspy.lexicon.classify import AD_FIELDS, PAGE_ONLY_STRONG, SensitiveResult, niche_support
from adspy.lexicon.match import Hit, Lexicon
from adspy.scoring.opportunity import RISK_LEVELS
from adspy.scoring.opportunity import reg_risk as anvisa_reg_risk

FLAG_FIELDS = AD_FIELDS | {"page_name"}
# campos da página de venda (texto e domínio), para medir o sinal dela no `desvio_pagina`
PAGE_FIELDS = frozenset({"landing", "domain"})

HIGH_FLAGS = frozenset({
    "glp1", "promessa_cura", "noticia_falsa", "celebridade", "remedio_controlado",
    "deepfake_suspeito", "cloaking_suspeito", "desvio_pagina",
})
MEDIUM_FLAGS = frozenset({"selo_orgao", "autoridade_medica", "antes_depois", "prescricao_online"})
DO_NOT_MODEL = frozenset({
    "remedio_controlado", "promessa_cura", "noticia_falsa", "celebridade", "deepfake_suspeito",
    "cloaking_suspeito", "desvio_pagina",
})
# funis em que remédio aparece vendido direto (sem consulta)
DIRECT_SALE_FUNNELS = frozenset({"loja", "cod_form", "whatsapp", "infoproduto"})
FLAG_ORDER = (
    "remedio_controlado", "glp1", "promessa_cura", "noticia_falsa", "celebridade",
    "deepfake_suspeito", "cloaking_suspeito", "desvio_pagina", "prescricao_online",
    "selo_orgao", "autoridade_medica", "antes_depois",
)
GLP1_DRUG_CONCEPT = "glp1_remedio"
DESVIO_MIN_CHARS = 40  # anúncio com menos texto que isso não dá para dizer que desvia


def _termos(hits: Iterable[Hit]) -> str:
    return ", ".join(dict.fromkeys(h.display or h.term for h in hits))


def flag_level(flags: Iterable[str]) -> str:
    """Nível de risco só pelas bandeiras (`baixo|medio|alto`)."""
    fs = set(flags)
    if fs & HIGH_FLAGS:
        return "alto"
    if fs & MEDIUM_FLAGS:
        return "medio"
    return "baixo"


def max_level(*niveis: str | None) -> str:
    """O maior nível na ordem baixo < medio < alto (None conta como baixo)."""
    return max((n if n in RISK_LEVELS else "baixo" for n in niveis), key=RISK_LEVELS.index)


def risk_flags(
    result: SensitiveResult,
    funnel: str | None,
    landing: Mapping[str, Any] | None,
    text_norm: str | None,
    lexicon: Lexicon | None = None,
    *,
    category: str | None = None,
    keep: Iterable[str] = (),
    min_score: float = 0.7,
) -> dict[str, Any]:
    """Bandeiras, `reg_risk`, `do_not_model` e os motivos em português (ver o topo do módulo).

    `keep`: bandeiras que não saem de texto e precisam ser mantidas (as da IA ou do usuário,
    como `deepfake_suspeito`). `category`: categoria do v4, repassada à regra da ANVISA.
    `lexicon` e `min_score` ficam na assinatura do contrato; os acertos já vêm em `result.hits`
    e os nichos da página já vêm filtrados pela nota mínima."""
    del lexicon, min_score
    hits = [h for h in result.hits if h.field in FLAG_FIELDS and h.kind != "negativo"]

    def por(dimension: str, key: str | None = None) -> list[Hit]:
        return [h for h in hits if h.dimension == dimension and (key is None or h.key == key)]

    flags: dict[str, str] = {}

    # remédio (termo R do nicho ou nome de GLP-1) vendido direto ou como "versão natural"
    remedios = [h for h in hits if h.dimension == "nicho" and h.kind == "remedio"]
    remedios += [h for h in por("risco", "glp1") if h.concept == GLP1_DRUG_CONCEPT]
    modificadores = por("risco", "remedio_modificador")
    if remedios:
        if funnel == "telemedicina":
            flags["prescricao_online"] = (
                f"Remédio com consulta online ({_termos(remedios)}): conferir a receita"
            )
        elif modificadores:
            flags["remedio_controlado"] = (
                f"Remédio vendido como alternativa ou sem receita ({_termos(remedios)} + "
                f"{_termos(modificadores)})"
            )
        elif funnel in DIRECT_SALE_FUNNELS:
            flags["remedio_controlado"] = (
                f"Remédio vendido direto, funil {funnel} ({_termos(remedios)})"
            )
    if glp1 := por("risco", "glp1"):
        flags["glp1"] = f"Cita GLP-1 ou caneta emagrecedora ({_termos(glp1)})"
    if cura := por("risco", "promessa_cura"):
        flags["promessa_cura"] = f"Promessa de cura ({_termos(cura)})"
    noticia, veiculo = por("gancho", "noticia"), por("risco", "noticia_falsa")
    if noticia and veiculo:
        flags["noticia_falsa"] = (
            f"Gancho de notícia com nome de veículo ({_termos(noticia)} + {_termos(veiculo)})"
        )
    if celeb := por("risco", "celebridade"):
        flags["celebridade"] = f"Cita pessoa pública ({_termos(celeb)}): conferir endosso"
    if selo := por("risco", "selo_orgao"):
        flags["selo_orgao"] = f"Selo de órgão ou comprovação ({_termos(selo)}): conferir"
    medico, instituicao = por("gancho", "autoridade_medica"), por("risco", "autoridade_medica")
    if medico and instituicao:
        flags["autoridade_medica"] = (
            f"Autoridade médica com instituição ({_termos(medico)} + {_termos(instituicao)})"
        )
    antes = por("gancho", "antes_depois")
    if antes and "emagrecimento" in result.niches:
        flags["antes_depois"] = (
            f"Antes e depois em emagrecimento ({_termos(antes)}): proibido pela Meta"
        )

    # página de venda
    if landing:
        if landing.get("cloaker_suspect"):
            flags["cloaking_suspeito"] = "Página de venda com sinal de cloaker"
        # página sensível atrás de anúncio de outro assunto (ou de assunto nenhum, como
        # "receita de bolo" levando a página de disfunção): a nota mínima do anúncio não importa,
        # só se ele fala de algum nicho da página; anúncio curto demais não conta, e a página
        # precisa dizer o nicho com sobra (conceitos fortes no texto e no domínio dela)
        apoio = niche_support(h for h in result.hits if h.field in PAGE_FIELDS)
        pagina = {
            n
            for n in (landing.get("sens_niches") or [])
            if n and apoio.get(n, (0, 0, False))[0] >= PAGE_ONLY_STRONG
        }
        anuncio = {n for n, s in result.ad_scores.items() if s > 0}
        if pagina and result.ad_chars >= DESVIO_MIN_CHARS and not pagina & anuncio:
            assunto = ", ".join(sorted(anuncio)) if anuncio else "outro assunto"
            flags["desvio_pagina"] = (
                f"Anúncio de {assunto} leva a página de {', '.join(sorted(pagina))}"
            )

    for f in keep:
        if f and f not in flags:
            flags[f] = (
                "Apresentador ou imagem possivelmente feitos por IA (marcado pela IA ou por você)"
                if f == "deepfake_suspeito"
                else "Marcado pela IA ou por você"
            )

    nomes = sorted(flags, key=lambda f: (FLAG_ORDER.index(f) if f in FLAG_ORDER else 99, f))
    reasons = [flags[f] for f in nomes]
    nivel_anvisa, termos_anvisa = anvisa_reg_risk(text_norm or "", category)
    if nivel_anvisa != "baixo" and termos_anvisa:
        reasons.append(f"Regra da ANVISA ({nivel_anvisa}): {', '.join(termos_anvisa[:5])}")
    return {
        "flags": nomes,
        "reg_risk": max_level(nivel_anvisa, flag_level(nomes)),
        "do_not_model": bool(set(nomes) & DO_NOT_MODEL),
        "reasons": reasons,
    }
