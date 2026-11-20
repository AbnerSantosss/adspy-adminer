"""Conceitos "Lá fora × Brasil" (plano v5, §2.3, N4).

`concept_markets` guarda, por conceito e país, quantos anúncios ativos, criativos e anunciantes
há e quando o conceito apareceu pela primeira e pela última vez (quem preenche é
`mine_tasks.rollup_concepts`). `cross_market(linhas, hoje)` compara o Brasil com o resto:

- `saturado_br`: 50 ou mais anúncios ativos e 15 ou mais anunciantes no Brasil;
- `chegando`: apareceu no Brasil há menos de 30 dias e lá fora 60 ou mais dias antes;
- `so_fora`: 2 ou mais países de fora com anúncios ativos, 10 ou mais no total, e nenhum
  anúncio ativo no Brasil;
- `presente`: está no Brasil e lá fora, sem cair nos casos acima.

Conceito só no Brasil (e não saturado) ou fraco demais lá fora fica de fora. `gap_days` é a
distância entre a primeira vez lá fora e a primeira vez no Brasil (sem Brasil: até hoje; número
negativo = o Brasil veio antes).

Traduções: o conceito automático do léxico (`nicho:subnicho:termo`) nasce de cada termo, então
"finasteride" (inglês) e "finasterida" (português) viram dois conceitos e a comparação entre
países sairia errada. `cross_market` junta numa família só os conceitos automáticos do mesmo
`nicho:subnicho` cujo termo dá a mesma chave em `concept_family` (sem `_`, "ph" como "f" e sem a
vogal final): finasteride/finasterida, metformin/metformina, glp_1/glp1, phentermine/fentermina.
A tabela continua por conceito; a junção é só na leitura (`Gap.members` lista os conceitos).
`load_gaps(session)` lê a tabela, aplica `cross_market` e junta criativos de exemplo; é o que a
rota `GET /sensitive/gaps` usa.
"""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from adspy.markets import GLOBAL
from adspy.models.sensitive import ConceptMarket

HOME = "BR"

SO_FORA = "so_fora"
CHEGANDO = "chegando"
PRESENTE = "presente"
SATURADO_BR = "saturado_br"
STATUSES = (SO_FORA, CHEGANDO, SATURADO_BR, PRESENTE)

# peso de cada situação na nota de oportunidade (saturado ainda aparece, lá embaixo)
STATUS_FACTOR = {SO_FORA: 1.0, CHEGANDO: 0.9, PRESENTE: 0.6, SATURADO_BR: 0.1}


@dataclass(slots=True)
class Gap:
    """Um conceito comparado entre o Brasil (`home`) e o resto do mundo."""

    concept: str
    niche: str | None
    status: str  # so_fora | chegando | presente | saturado_br
    opportunity: float  # nota para ordenar (maior = melhor oportunidade)
    gap_days: int | None  # dias entre a 1ª vez lá fora e a 1ª vez no Brasil (ou até hoje)
    home: str = HOME
    home_ads_active: int = 0
    home_creatives: int = 0
    home_pages: int = 0
    home_first_seen: date | None = None
    home_last_seen: date | None = None
    abroad_ads_active: int = 0
    abroad_creatives: int = 0
    abroad_pages: int = 0  # soma por país (o mesmo anunciante em 2 países conta 2 vezes)
    abroad_first_seen: date | None = None
    abroad_last_seen: date | None = None
    abroad_countries: list[str] = field(default_factory=list)  # com anúncio ativo, do maior
    countries: list[dict[str, Any]] = field(default_factory=list)  # uma linha por país
    examples: list[int] = field(default_factory=list)  # ids de criativo
    members: list[str] = field(default_factory=list)  # conceitos da família (traduções)

    def as_dict(self) -> dict[str, Any]:
        def iso(d: date | None) -> str | None:
            return d.isoformat() if d else None

        return {
            "concept": self.concept,
            "niche": self.niche,
            "status": self.status,
            "opportunity": round(self.opportunity, 3),
            "gap_days": self.gap_days,
            "home": self.home,
            "home_ads_active": self.home_ads_active,
            "home_creatives": self.home_creatives,
            "home_pages": self.home_pages,
            "home_first_seen": iso(self.home_first_seen),
            "home_last_seen": iso(self.home_last_seen),
            "abroad_ads_active": self.abroad_ads_active,
            "abroad_creatives": self.abroad_creatives,
            "abroad_pages": self.abroad_pages,
            "abroad_first_seen": iso(self.abroad_first_seen),
            "abroad_last_seen": iso(self.abroad_last_seen),
            "abroad_countries": list(self.abroad_countries),
            "countries": [
                {**c, "first_seen": iso(c.get("first_seen")), "last_seen": iso(c.get("last_seen"))}
                for c in self.countries
            ],
            "examples": list(self.examples),
            "members": list(self.members),
        }


def _get(x: Any, name: str, default: Any = None) -> Any:
    if isinstance(x, Mapping):
        return x.get(name, default)
    return getattr(x, name, default)


def _as_date(v: Any) -> date | None:
    if v is None or v == "":
        return None
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    try:
        return date.fromisoformat(str(v)[:10])
    except ValueError:
        return None


def _min(a: date | None, b: date | None) -> date | None:
    if a is None:
        return b
    if b is None:
        return a
    return min(a, b)


def _max(a: date | None, b: date | None) -> date | None:
    if a is None:
        return b
    if b is None:
        return a
    return max(a, b)


def concept_family(concept: str) -> str:
    """Chave que junta as traduções de um conceito automático (`nicho:subnicho:termo`).

    "calvicie:calvicie_masculina:finasteride" e "...:finasterida" dão a mesma chave. Conceito
    nomeado à mão (sem os dois `:`) fica como está."""
    partes = concept.split(":")
    if len(partes) != 3 or not partes[2]:
        return concept
    termo = partes[2].replace("_", "").replace("ph", "f")
    if len(termo) >= 6 and termo[-1] in "aeo":
        termo = termo[:-1]
    return f"{partes[0]}:{partes[1]}:{termo}"


def _merge_country(linhas: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Soma as linhas do mesmo país (conceitos da mesma família)."""
    por_pais: dict[str, dict[str, Any]] = {}
    for x in linhas:
        atual = por_pais.get(x["country"])
        if atual is None:
            por_pais[x["country"]] = dict(x)
            continue
        for k in ("ads_active", "creatives", "pages"):
            atual[k] += x[k]
        atual["first_seen"] = _min(atual["first_seen"], x["first_seen"])
        atual["last_seen"] = _max(atual["last_seen"], x["last_seen"])
    return list(por_pais.values())


def cross_market(
    rows: Iterable[Any],
    today: date | datetime,
    *,
    home: str = HOME,
    merge_translations: bool = True,
    min_abroad_countries: int = 2,
    min_abroad_ads: int = 10,
    arriving_days: int = 30,
    lead_days: int = 60,
    saturated_ads: int = 50,
    saturated_pages: int = 15,
) -> list[Gap]:
    """Compara cada conceito entre o Brasil e o resto (ver o topo do módulo).

    `rows`: linhas de `concept_markets` (objetos ou dicts com `concept`, `niche`, `country`,
    `ads_active`, `creatives`, `pages`, `first_seen`, `last_seen`). Linhas `GLOBAL` (sem país)
    não entram. Com `merge_translations`, as traduções de um conceito automático viram uma
    família só (ver o topo); o nome que fica é o do conceito com mais criativos, e a soma por
    país conta duas vezes o anúncio que tem as duas grafias. Devolve da maior oportunidade para
    a menor.
    """
    hoje = _as_date(today) or date.today()
    por_conceito: dict[str, list[dict[str, Any]]] = defaultdict(list)
    nichos: dict[str, str] = {}
    for r in rows:
        conceito = _get(r, "concept")
        pais = (_get(r, "country") or "").upper()
        if not conceito or not pais or pais == GLOBAL:
            continue
        if _get(r, "niche") and conceito not in nichos:
            nichos[conceito] = _get(r, "niche")
        por_conceito[conceito].append(
            {
                "country": pais,
                "ads_active": int(_get(r, "ads_active") or 0),
                "creatives": int(_get(r, "creatives") or 0),
                "pages": int(_get(r, "pages") or 0),
                "first_seen": _as_date(_get(r, "first_seen")),
                "last_seen": _as_date(_get(r, "last_seen")),
            }
        )

    familias: dict[str, list[str]] = defaultdict(list)
    for conceito in por_conceito:
        familias[concept_family(conceito) if merge_translations else conceito].append(conceito)

    out: list[Gap] = []
    for membros in familias.values():
        # o nome da família: o conceito com mais criativos
        membros.sort(key=lambda c: (-sum(x["creatives"] for x in por_conceito[c]), c))
        conceito = membros[0]
        if len(membros) == 1:
            linhas = por_conceito[conceito]
        else:
            linhas = _merge_country([x for c in membros for x in por_conceito[c]])
        linhas.sort(key=lambda x: (x["country"] != home, -x["ads_active"], -x["creatives"],
                                   x["country"]))
        casa = next((x for x in linhas if x["country"] == home), None)
        fora = [x for x in linhas if x["country"] != home]
        nicho = next((nichos[c] for c in membros if c in nichos), None)
        g = Gap(concept=conceito, niche=nicho, status="", opportunity=0.0,
                gap_days=None, home=home, countries=linhas, members=list(membros))
        if casa:
            g.home_ads_active = casa["ads_active"]
            g.home_creatives = casa["creatives"]
            g.home_pages = casa["pages"]
            g.home_first_seen = casa["first_seen"]
            g.home_last_seen = casa["last_seen"]
        for x in fora:
            g.abroad_ads_active += x["ads_active"]
            g.abroad_creatives += x["creatives"]
            g.abroad_pages += x["pages"]
            g.abroad_first_seen = _min(g.abroad_first_seen, x["first_seen"])
            g.abroad_last_seen = _max(g.abroad_last_seen, x["last_seen"])
        g.abroad_countries = [x["country"] for x in fora if x["ads_active"] > 0]
        tem_casa = g.home_creatives > 0
        tem_fora = g.abroad_creatives > 0

        if g.home_ads_active >= saturated_ads and g.home_pages >= saturated_pages:
            g.status = SATURADO_BR
        elif (
            tem_casa
            and tem_fora
            and g.home_first_seen is not None
            and g.abroad_first_seen is not None
            and (hoje - g.home_first_seen).days < arriving_days
            and (g.home_first_seen - g.abroad_first_seen).days >= lead_days
        ):
            g.status = CHEGANDO
        elif (
            g.home_ads_active == 0
            and len(g.abroad_countries) >= min_abroad_countries
            and g.abroad_ads_active >= min_abroad_ads
        ):
            g.status = SO_FORA
        elif tem_casa and tem_fora:
            g.status = PRESENTE
        else:
            continue

        if g.abroad_first_seen is not None:
            fim = g.home_first_seen if tem_casa and g.home_first_seen else hoje
            g.gap_days = (fim - g.abroad_first_seen).days
        n_paises = max(1, len(g.abroad_countries))
        g.opportunity = (
            math.log1p(g.abroad_ads_active)
            * (1 + 0.2 * (n_paises - 1))
            / (1 + g.home_ads_active / 10)
            * STATUS_FACTOR[g.status]
        )
        out.append(g)
    out.sort(key=lambda x: (-x.opportunity, x.concept))
    return out


# --------------------------------------------------------------------------- leitura do banco

_EXAMPLES_SQL = """
SELECT concept, id FROM (
    SELECT x.concept, c.id,
           row_number() OVER (
               PARTITION BY x.concept
               ORDER BY c.is_active DESC, c.active_ads DESC, c.last_seen_at DESC, c.id DESC
           ) AS rn
    FROM creative_sensitive cs
    JOIN creatives c ON c.id = cs.creative_id
    CROSS JOIN LATERAL unnest(cs.concepts) AS x(concept)
    WHERE x.concept = ANY(:conceitos)
      AND cs.status = 'sensivel'
      AND coalesce(cs.user_verdict, '') <> 'nao_sensivel'
      AND ({onde})
) t
WHERE rn <= :n
ORDER BY concept, rn
"""


def _examples(
    session: Session, gaps: list[Gap], *, home: str, at_home: bool, n: int
) -> dict[str, list[int]]:
    """Até `n` criativos por gap (alternando entre os conceitos da família)."""
    conceitos = sorted({c for g in gaps for c in (g.members or [g.concept])})
    if not conceitos or n <= 0:
        return {}
    onde = ":home = ANY(c.countries)" if at_home else "NOT (:home = ANY(c.countries))"
    rows = session.execute(
        text(_EXAMPLES_SQL.format(onde=onde)),
        {"conceitos": conceitos, "home": home, "n": n},
    ).all()
    por_conceito: dict[str, list[int]] = defaultdict(list)
    for conceito, ident in rows:
        por_conceito[conceito].append(int(ident))
    out: dict[str, list[int]] = {}
    for g in gaps:
        listas = [por_conceito.get(c, []) for c in (g.members or [g.concept])]
        ids: list[int] = []
        for i in range(n):
            for lista in listas:
                if i < len(lista) and lista[i] not in ids:
                    ids.append(lista[i])
        out[g.concept] = ids[:n]
    return out


def load_gaps(
    session: Session,
    today: date | datetime | None = None,
    *,
    statuses: Iterable[str] | None = None,
    niche: str | None = None,
    limit: int | None = None,
    examples: int = 3,
    home: str = HOME,
) -> list[Gap]:
    """`cross_market` sobre a tabela `concept_markets`, com até `examples` criativos de exemplo
    por conceito (de fora para `so_fora`/`chegando`, do Brasil para os outros)."""
    q = select(ConceptMarket)
    if niche:
        q = q.where(ConceptMarket.niche == niche)
    gaps = cross_market(session.scalars(q).all(), today or date.today(), home=home)
    if statuses is not None:
        quero = set(statuses)
        gaps = [g for g in gaps if g.status in quero]
    if limit is not None:
        gaps = gaps[:limit]
    if examples > 0 and gaps:
        de_fora = [g for g in gaps if g.status in (SO_FORA, CHEGANDO)]
        de_casa = [g for g in gaps if g.status not in (SO_FORA, CHEGANDO)]
        ex = _examples(session, de_fora, home=home, at_home=False, n=examples)
        ex.update(_examples(session, de_casa, home=home, at_home=True, n=examples))
        for g in gaps:
            g.examples = ex.get(g.concept, [])
    return gaps
