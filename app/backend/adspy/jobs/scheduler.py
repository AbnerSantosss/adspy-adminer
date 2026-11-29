"""Agendador (plano-backend §12.3) e regras de ritmo da coleta (§6.3).

`tick(session)` roda a cada 60 s dentro do `worker-geral`. Ele só ENFILEIRA tarefas na fila
`collect`; quem executa é o worker de coleta. As regras:

- janela de coleta (`settings.collect_window`; o `COLLECT_WINDOW` do `.env` só vale como padrão);
- orçamento diário de anúncios lidos (`settings.collect_daily_ad_budget`; `.env` como padrão);
- pausa por bloqueio (`settings.collect_paused_until`);
- recuperação de atraso: alvo vencido gera UMA tarefa e `next_run_at` passa a contar de agora;
- prioridade: páginas `watch` (10), palavras-chave (50), páginas `auto` (100);
- fatia por mercado (plano v3, A-02): o orçamento diário das palavras-chave é dividido entre os
  grupos de mercado na proporção de `settings.collect_market_weights`; grupo que já usou a
  fatia do dia espera o dia seguinte, sem tirar a vez dos outros. Dentro do grupo as palavras
  entram em rodízio por país. Piso: todo país ativo tem ao menos uma coleta por dia, enfileirada
  ANTES das fatias, com prioridade própria e com o seu `max_ads` reservado no orçamento global
  (o total do dia não passa do orçamento + um `max_ads`);
- tarefas diárias (§12.3): `rollup_day`, `revalidate_landings` e `cleanup_media` uma vez por dia
  civil, fora da janela e do orçamento (não leem a Meta); a chave `daily_tasks_last_run` em
  `settings` guarda o último dia;
- `cleanup_ops` (limpeza de tarefas antigas e checagem da cota de disco) junto das diárias;
- tarefas com horário (`send_digest` só com SMTP, `backup_db`): uma vez por dia civil, quando o
  horário configurado passa (`digest_time`, `backup_time`); PC desligado na hora = roda ao ligar;
- `rollup_day` do dia corrente também a cada 60 min (chave `rollup_hourly_last_run`), para as
  estatísticas e a temperatura refletirem as coletas feitas durante o dia;
- coleta dos nichos sensíveis (plano v5 §2.2): uma fatia própria do orçamento
  (`sensitive_collect.daily_share_pct`, padrão 35%) dividida pelos grupos de mercado com os pesos
  de `sensitive_collect.market_weights`. Entram nela as palavras com nicho sensível que não são
  manuais (`sens_niche` preenchido e `source <> 'manual'`) e as páginas da bola de neve sensível
  (`tracking = 'auto'` com `sens_promoted_at`), estas com no máximo metade da fatia do grupo.
  Piso próprio: BR e US têm uma coleta por dia de cada nicho prioritário
  (`priority_categories`); os outros países de `sensitive_countries`, uma por dia, alternando
  esses nichos. O que a coleta sensível não vai usar no dia volta para a geral. Com a coleta
  sensível desligada, ou sem palavras e páginas sensíveis, tudo funciona como antes;
- `sensitive_keywords_sync` (fila `ops`) junto das diárias, quando há léxico ou palavras sensíveis;
- reconferência do topo (`_enqueue_recheck_pages`): até `recheck_pages_per_day` páginas por dia
  (padrão 25), as donas dos melhores anúncios de "Para modelar" que a coleta não vê há
  `RECHECK_STALE_DAYS` dias. Roda antes das palavras, com teto de `RECHECK_MAX_ADS` anúncios por
  página, e é ela que mantém o topo da lista conferido (ver [[aba-para-modelar]]).
"""

from __future__ import annotations

import copy
import logging
import math
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta, timezone, tzinfo

from sqlalchemy import and_, case, exists, func, or_, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from adspy.config import settings
from adspy.jobs import queue
from adspy.markets import DEFAULT_MARKET_WEIGHTS, GROUPS, group_of, normalize_country
from adspy.models import Ad, CollectRun, Creative, Job, Keyword, LexiconTerm, Page, Setting
from adspy.seeds.data import SETTINGS_DEFAULTS_STATIC

log = logging.getLogger(__name__)

# chaves de `settings` (tabela) usadas pela coleta; já existem na carga inicial
PAUSED_UNTIL_KEY = "collect_paused_until"
BUDGET_USED_KEY = "collect_budget_used"
DAILY_LAST_RUN_KEY = "daily_tasks_last_run"
HOURLY_ROLLUP_KEY = "rollup_hourly_last_run"
HOURLY_ROLLUP_EVERY = timedelta(minutes=60)
DIGEST_TIME_DEFAULT = "08:00"
BACKUP_TIME_DEFAULT = "03:30"

QUEUE_COLLECT = "collect"
PRIORITY_PAGE_WATCH = 10
PRIORITY_KEYWORD = 50
PRIORITY_KEYWORD_FLOOR = 5  # piso de uma coleta por país por dia: roda antes de tudo
PRIORITY_PAGE_AUTO = 100
PRIORITY_PAGE_RECHECK = 20  # reconferência do topo: depois dos concorrentes, antes das palavras
QUEUE_OPS = "ops"
QUEUE_COMPUTE = "compute"
QUEUE_ENRICH = "enrich"
QUEUE_MEDIA = "media"
PRIORITY_DAILY = 80


# --------------------------------------------------------------------------- tempo e fuso


def get_tz(name: str | tzinfo | None = None) -> tzinfo:
    """Fuso horário pelo nome (padrão `settings.tz`). Sem banco de fusos, cai em -03:00 (Brasil)."""
    if isinstance(name, tzinfo):
        return name
    nome = name or settings.tz
    try:
        from zoneinfo import ZoneInfo

        return ZoneInfo(nome)
    except Exception:
        if nome == "America/Sao_Paulo":
            return timezone(timedelta(hours=-3))  # o Brasil não tem horário de verão desde 2019
        return UTC


def utcnow() -> datetime:
    return datetime.now(UTC)


def _aware(now: datetime) -> datetime:
    return now if now.tzinfo is not None else now.replace(tzinfo=UTC)


def local_day(now: datetime | None = None, tz: str | tzinfo | None = None) -> date:
    """Dia civil de `now` no fuso do sistema."""
    return _aware(now or utcnow()).astimezone(get_tz(tz)).date()


def _day_bounds(day: date, tz: tzinfo) -> tuple[datetime, datetime]:
    inicio = datetime.combine(day, time.min, tzinfo=tz)
    fim = datetime.combine(day + timedelta(days=1), time.min, tzinfo=tz)
    return inicio, fim


def _parse_hhmm(texto: str) -> int:
    h, m = texto.strip().split(":")
    minutos = int(h) * 60 + int(m)
    if not 0 <= minutos <= 24 * 60:
        raise ValueError(texto)
    return minutos


def is_within_window(now: datetime, window: str | None, tz: str | tzinfo | None = None) -> bool:
    """True se `now` cai dentro da janela "HH:MM-HH:MM" (fuso `tz`).

    O fim é exclusivo. Janela que cruza a meia-noite ("22:00-06:00") é aceita; "00:00-24:00" ou
    início igual ao fim valem o dia todo. Janela vazia ou inválida não restringe nada.
    """
    if not window or not window.strip():
        return True
    try:
        ini_txt, fim_txt = window.split("-")
        inicio, fim = _parse_hhmm(ini_txt), _parse_hhmm(fim_txt)
    except ValueError:
        log.warning("COLLECT_WINDOW inválida ('%s'); a janela será ignorada", window)
        return True
    if inicio == fim:
        return True
    local = _aware(now).astimezone(get_tz(tz))
    minuto = local.hour * 60 + local.minute
    if inicio < fim:
        return inicio <= minuto < fim
    return minuto >= inicio or minuto < fim


# --------------------------------------------------------------------------- settings (JSONB)


def get_setting(session: Session, key: str, default=None):
    row = session.get(Setting, key, populate_existing=True)  # sem cache velho
    if row is None or row.value is None:
        return default
    return row.value


def set_setting(session: Session, key: str, value) -> None:
    stmt = pg_insert(Setting).values(key=key, value=value)
    session.execute(
        stmt.on_conflict_do_update(index_elements=["key"], set_={"value": stmt.excluded.value})
    )


def get_paused_until(session: Session) -> datetime | None:
    """`collect_paused_until` como datetime com fuso; None se ausente, vazio ou inválido."""
    valor = get_setting(session, PAUSED_UNTIL_KEY)
    if not valor or not isinstance(valor, str):
        return None
    try:
        return _aware(datetime.fromisoformat(valor))
    except ValueError:
        log.warning("Valor inválido em %s: %r", PAUSED_UNTIL_KEY, valor)
        return None


def set_paused_until(session: Session, until: datetime) -> None:
    set_setting(session, PAUSED_UNTIL_KEY, _aware(until).isoformat())


# --------------------------------------------------------------------------- orçamento


def ads_seen_today(session: Session, now: datetime | None = None) -> int:
    """Anúncios lidos nas coletas iniciadas hoje (dia civil no fuso do sistema)."""
    tz = get_tz()
    inicio, fim = _day_bounds(local_day(now, tz), tz)
    total = session.execute(
        select(func.coalesce(func.sum(CollectRun.ads_seen), 0)).where(
            CollectRun.started_at >= inicio, CollectRun.started_at < fim
        )
    ).scalar_one()
    return int(total)


def get_collect_window(session: Session) -> str:
    """Janela de coleta: `settings.collect_window`, ou o `.env` se a chave não existir."""
    valor = get_setting(session, "collect_window", settings.collect_window)
    return valor if isinstance(valor, str) else settings.collect_window


def get_daily_budget(session: Session) -> int:
    """Orçamento diário de anúncios: `settings.collect_daily_ad_budget`, ou o `.env`."""
    valor = get_setting(session, "collect_daily_ad_budget", settings.collect_daily_ad_budget)
    if isinstance(valor, bool) or not isinstance(valor, (int, float)):
        return settings.collect_daily_ad_budget
    return int(valor)


def budget_exhausted(session: Session, now: datetime | None = None) -> bool:
    return ads_seen_today(session, now) >= get_daily_budget(session)


def blocked_runs_today(session: Session, now: datetime | None = None) -> int:
    tz = get_tz()
    inicio, fim = _day_bounds(local_day(now, tz), tz)
    return int(
        session.execute(
            select(func.count())
            .select_from(CollectRun)
            .where(
                CollectRun.status == "blocked",
                CollectRun.started_at >= inicio,
                CollectRun.started_at < fim,
            )
        ).scalar_one()
    )


def collect_gate(
    session: Session, now: datetime | None = None, *, manual: bool = False
) -> str | None:
    """Motivo (em português) para NÃO coletar agora, ou None se pode coletar.

    A pausa por bloqueio vale sempre; janela e orçamento não valem para coleta manual (botão).
    """
    agora = _aware(now or utcnow())
    ate = get_paused_until(session)
    if ate is not None and ate > agora:
        return f"coleta pausada por bloqueio até {ate.astimezone(get_tz()):%d/%m %H:%M}"
    if manual:
        return None
    janela = get_collect_window(session)
    if not is_within_window(agora, janela):
        return f"fora da janela de coleta ({janela})"
    if budget_exhausted(session, agora):
        return f"orçamento diário de {get_daily_budget(session)} anúncios esgotado"
    return None


# --------------------------------------------------------------------------- tick


@dataclass
class TickResult:
    keywords: int = 0  # tarefas collect_keyword enfileiradas
    pages: int = 0  # tarefas collect_page enfileiradas
    skipped: str | None = None  # motivo de não ter enfileirado nada (pausa, janela, orçamento)
    daily: int = 0  # tarefas diárias enfileiradas neste tick (não entram em `total`)
    hourly: int = 0  # rollup do dia corrente enfileirado neste tick (0 ou 1)
    timed: int = 0  # resumo diário e backup enfileirados neste tick

    @property
    def total(self) -> int:
        return self.keywords + self.pages


# --------------------------------------------------------------------------- fatia por mercado

MARKET_WEIGHTS_KEY = "collect_market_weights"


def get_market_weights(session: Session) -> dict[str, float]:
    """Peso de cada grupo de mercado (`settings.collect_market_weights` + padrões)."""
    pesos = dict(DEFAULT_MARKET_WEIGHTS)
    valor = get_setting(session, MARKET_WEIGHTS_KEY)
    if isinstance(valor, dict):
        for grupo in GROUPS:
            v = valor.get(grupo)
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                pesos[grupo] = max(0.0, float(v))
    return pesos


def market_budgets(session: Session, budget: int | None = None) -> dict[str, int]:
    """Anúncios por dia que cada grupo pode ler: orçamento × peso ÷ soma dos pesos.

    Sem `budget`, divide o orçamento diário inteiro (é o que a tela de execuções mostra). O
    agendador passa só a parte da coleta geral: o orçamento menos o que a coleta sensível vai
    usar no dia (`SensitivePlan.total_need`).
    """
    pesos = get_market_weights(session)
    total = sum(pesos.values())
    orcamento = get_daily_budget(session) if budget is None else max(0, int(budget))
    if total <= 0:  # tudo zerado: divide por igual em vez de parar a coleta
        return {g: orcamento // len(GROUPS) for g in GROUPS}
    return {g: int(orcamento * pesos[g] / total) for g in GROUPS}


# --------------------------------------------------------------------------- coleta sensível

SENSITIVE_COLLECT_KEY = "sensitive_collect"
SENSITIVE_COUNTRIES_KEY = "sensitive_countries"
PRIORITY_NICHES_KEY = "priority_categories"
FOCUS_FACTOR = 3  # país de `focus_countries` recebe 3 coletas para cada 1 dos outros
SENSITIVE_PAGE_SHARE = 0.5  # páginas sensíveis: no máximo metade da fatia sensível do grupo
SENSITIVE_PAGE_FACTOR = 1.5  # max_ads da página sensível = anúncios ativos vistos × 1,5...
SENSITIVE_PAGE_MAX_ADS = (50, 300)  # ...entre 50 e 300


def _is_number(valor: object) -> bool:
    return isinstance(valor, (int, float)) and not isinstance(valor, bool)


def _sensitive_defaults() -> dict:
    return copy.deepcopy(SETTINGS_DEFAULTS_STATIC.get(SENSITIVE_COLLECT_KEY) or {})


def get_sensitive_config(session: Session) -> dict:
    """`sensitive_collect` mesclado com os padrões da semente, mais `countries` e `priority`.

    Valor de tipo errado na tabela cai no padrão (um número digitado como texto não derruba o
    agendador). `countries` vem de `sensitive_countries` (códigos normalizados, sem repetição)
    e `priority` de `priority_categories` (os nichos prioritários do piso).
    """
    padrao = _sensitive_defaults()
    cfg: dict = dict(padrao)
    valor = get_setting(session, SENSITIVE_COLLECT_KEY)
    if isinstance(valor, dict):
        for chave, v in valor.items():
            base = padrao.get(chave)
            if chave not in padrao:
                cfg[chave] = v
            elif isinstance(base, bool):
                if isinstance(v, bool):
                    cfg[chave] = v
            elif _is_number(base):
                if _is_number(v):
                    cfg[chave] = v
            elif isinstance(base, dict):
                if isinstance(v, dict):
                    cfg[chave] = {**base, **{k: x for k, x in v.items() if _is_number(x)}}
            elif isinstance(base, list):
                if isinstance(v, list):
                    cfg[chave] = list(v)
            else:
                cfg[chave] = v
    cfg["enabled"] = bool(cfg.get("enabled", False))
    cfg["daily_share_pct"] = min(100.0, max(0.0, float(cfg.get("daily_share_pct") or 0)))

    paises = get_setting(session, SENSITIVE_COUNTRIES_KEY)
    if not isinstance(paises, list):
        paises = list(SETTINGS_DEFAULTS_STATIC.get(SENSITIVE_COUNTRIES_KEY) or [])
    codigos: list[str] = []
    for p in paises:
        c = normalize_country(p) if isinstance(p, str) else ""
        if c and c not in codigos:
            codigos.append(c)
    cfg["countries"] = codigos

    nichos = get_setting(session, PRIORITY_NICHES_KEY)
    if not isinstance(nichos, list):
        nichos = list(SETTINGS_DEFAULTS_STATIC.get(PRIORITY_NICHES_KEY) or [])
    cfg["priority"] = list(dict.fromkeys(n for n in nichos if isinstance(n, str) and n))
    return cfg


def sensitive_int(cfg: dict, key: str, minimum: int = 0) -> int:
    """Inteiro de `sensitive_collect` (padrão da semente se o valor não for número)."""
    padrao = _sensitive_defaults().get(key, minimum)
    valor = cfg.get(key, padrao)
    if not _is_number(valor):
        valor = padrao if _is_number(padrao) else minimum
    return max(minimum, int(valor))


def sensitive_keyword_clause():
    """Palavra da coleta sensível: tem nicho sensível e não é manual (manuais ficam na geral)."""
    return and_(Keyword.sens_niche.is_not(None), Keyword.source != "manual")


def general_keyword_clause():
    """Palavra da coleta geral: sem nicho sensível, ou cadastrada à mão pelo usuário."""
    return or_(Keyword.sens_niche.is_(None), Keyword.source == "manual")


def sensitive_page_clause():
    """Página da bola de neve sensível: `auto` promovida por anúncios sensíveis."""
    return and_(Page.tracking == "auto", Page.sens_promoted_at.is_not(None))


def keyword_available_clause(now: datetime, cfg: dict):
    """Palavra sem poda automática, ou podada há `prune_retry_days` (volta para um reteste)."""
    retry = timedelta(days=sensitive_int(cfg, "prune_retry_days", 1))
    return or_(Keyword.auto_paused_at.is_(None), Keyword.auto_paused_at <= now - retry)


def job_max_ads(keyword_max_ads: int | None, payload_max_ads: object = None) -> int:
    """Anúncios que uma tarefa de palavra-chave lê: o `max_ads` da palavra, ou o teto da tarefa
    (`payload.max_ads`, usado pelo piso sensível) se for menor."""
    base = max(0, int(keyword_max_ads or 0))
    if _is_number(payload_max_ads) and int(payload_max_ads) > 0:
        teto = int(payload_max_ads)
        return min(base, teto) if base else teto
    return base


def sensitive_page_max_ads_many(session: Session, page_ids) -> dict[int, int]:
    """`max_ads` da coleta de cada página sensível: anúncios ativos vistos × 1,5, entre 50 e 300."""
    ids = sorted({int(i) for i in page_ids})
    if not ids:
        return {}
    ativos = {
        int(pid): int(n)
        for pid, n in session.execute(
            select(Ad.page_id, func.count())
            .where(Ad.page_id.in_(ids), Ad.is_active.is_(True))
            .group_by(Ad.page_id)
        )
    }
    minimo, maximo = SENSITIVE_PAGE_MAX_ADS
    return {
        i: min(maximo, max(minimo, math.ceil(ativos.get(i, 0) * SENSITIVE_PAGE_FACTOR)))
        for i in ids
    }


def sensitive_page_max_ads(session: Session, page_id: int) -> int:
    return sensitive_page_max_ads_many(session, [page_id])[int(page_id)]


def sensitive_budgets(
    session: Session, cfg: dict | None = None, budget: int | None = None
) -> dict[str, int]:
    """Fatia sensível de cada grupo: orçamento × `daily_share_pct` × peso ÷ soma dos pesos.

    Com 15 000 e os padrões: 5 250 no total, US 1 837, BR 1 312, Europa 1 312, latam 525 e
    outros 262. Coleta sensível desligada = tudo zero.
    """
    cfg = cfg if cfg is not None else get_sensitive_config(session)
    if not cfg["enabled"]:
        return dict.fromkeys(GROUPS, 0)
    orcamento = get_daily_budget(session) if budget is None else max(0, int(budget))
    total = int(orcamento * cfg["daily_share_pct"] / 100)
    pesos_cfg = cfg.get("market_weights") if isinstance(cfg.get("market_weights"), dict) else {}
    pesos = {
        g: max(0.0, float(pesos_cfg[g])) if _is_number(pesos_cfg.get(g)) else 0.0 for g in GROUPS
    }
    soma = sum(pesos.values())
    if soma <= 0:
        return {g: total // len(GROUPS) for g in GROUPS}
    return {g: int(total * pesos[g] / soma) for g in GROUPS}


# --------------------------------------------------------------------------- uso do dia


def _today_clause(now: datetime | None):
    tz = get_tz()
    inicio, fim = _day_bounds(local_day(now, tz), tz)
    return and_(CollectRun.started_at >= inicio, CollectRun.started_at < fim)


def _end_of_day(now: datetime) -> datetime:
    tz = get_tz()
    return _day_bounds(local_day(now, tz), tz)[1]


def market_usage_today(
    session: Session, now: datetime | None = None, *, sensitive: bool | None = None
) -> dict[str, int]:
    """Anúncios lidos hoje, somados por grupo de mercado.

    `sensitive=None` (padrão, o que a tela mostra): todas as coletas de palavra-chave.
    `False`: só as palavras da coleta geral. `True`: palavras E páginas da coleta sensível.
    """
    stmt = select(CollectRun.country, func.coalesce(func.sum(CollectRun.ads_seen), 0)).where(
        _today_clause(now)
    )
    if sensitive is None:
        stmt = stmt.where(CollectRun.keyword_id.is_not(None))
    elif sensitive is False:
        stmt = stmt.join(Keyword, Keyword.id == CollectRun.keyword_id).where(
            general_keyword_clause()
        )
    else:
        stmt = (
            stmt.outerjoin(Keyword, Keyword.id == CollectRun.keyword_id)
            .outerjoin(Page, Page.id == CollectRun.page_id)
            .where(
                or_(
                    and_(Keyword.id.is_not(None), sensitive_keyword_clause()),
                    and_(Page.id.is_not(None), sensitive_page_clause()),
                )
            )
        )
    uso = dict.fromkeys(GROUPS, 0)
    for pais, lidos in session.execute(stmt.group_by(CollectRun.country)):
        uso[group_of(pais)] += int(lidos)
    return uso


def _sensitive_page_usage_today(session: Session, now: datetime) -> dict[str, int]:
    """Anúncios lidos hoje pelas páginas da bola de neve sensível, por grupo."""
    uso = dict.fromkeys(GROUPS, 0)
    for pais, lidos in session.execute(
        select(CollectRun.country, func.coalesce(func.sum(CollectRun.ads_seen), 0))
        .join(Page, Page.id == CollectRun.page_id)
        .where(_today_clause(now), sensitive_page_clause())
        .group_by(CollectRun.country)
    ):
        uso[group_of(pais)] += int(lidos)
    return uso


@dataclass(frozen=True)
class QueuedCollect:
    """Uma coleta na fila ou rodando: país, custo (anúncios), se é sensível e o nicho."""

    country: str
    cost: int
    sensitive: bool = False
    niche: str | None = None


def _int_or_none(valor: object) -> int | None:
    if isinstance(valor, bool):
        return None
    try:
        return int(valor)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None


def _queued_keywords(session: Session) -> list[QueuedCollect]:
    """Tarefas de palavra-chave na fila ou rodando (custo = `job_max_ads`)."""
    pedidos: list[tuple[int, object]] = []
    for payload in session.execute(
        select(Job.payload).where(
            Job.kind == "collect_keyword", Job.status.in_(("pending", "running"))
        )
    ).scalars():
        if not isinstance(payload, dict):
            continue
        kid = _int_or_none(payload.get("keyword_id"))
        if kid is not None:
            pedidos.append((kid, payload.get("max_ads")))
    if not pedidos:
        return []
    por_id = {
        row.id: row
        for row in session.execute(
            select(
                Keyword.id, Keyword.country, Keyword.max_ads, Keyword.sens_niche, Keyword.source
            ).where(Keyword.id.in_({k for k, _ in pedidos}))
        )
    }
    fila: list[QueuedCollect] = []
    for kid, teto in pedidos:
        row = por_id.get(kid)
        if row is None:
            continue
        sensivel = row.sens_niche is not None and row.source != "manual"
        fila.append(
            QueuedCollect(
                normalize_country(row.country),
                job_max_ads(row.max_ads, teto),
                sensivel,
                row.sens_niche if sensivel else None,
            )
        )
    return fila


def _queued_sensitive_pages(session: Session) -> list[QueuedCollect]:
    """Coletas de página sensível na fila ou rodando (custo = `sensitive_page_max_ads`)."""
    ids = [
        i
        for i in (
            _int_or_none(p.get("page_id")) if isinstance(p, dict) else None
            for p in session.execute(
                select(Job.payload).where(
                    Job.kind == "collect_page", Job.status.in_(("pending", "running"))
                )
            ).scalars()
        )
        if i is not None
    ]
    if not ids:
        return []
    paises = {
        pid: normalize_country(pais or "BR")
        for pid, pais in session.execute(
            select(Page.id, Page.home_country).where(Page.id.in_(ids), sensitive_page_clause())
        )
    }
    custos = sensitive_page_max_ads_many(session, paises)
    return [QueuedCollect(paises[i], custos[i], True) for i in ids if i in paises]


def _keyword_runs_today(
    session: Session, now: datetime, *, sensitive: bool | None = None
) -> dict[str, int]:
    """Coletas de palavra-chave que terminaram hoje (ok ou parcial), contadas por país.

    `sensitive=False` conta só as da coleta geral; `True`, só as da sensível.
    """
    stmt = select(CollectRun.country, func.count()).where(
        CollectRun.keyword_id.is_not(None),
        CollectRun.status.in_(("ok", "partial")),
        _today_clause(now),
    )
    if sensitive is not None:
        stmt = stmt.join(Keyword, Keyword.id == CollectRun.keyword_id).where(
            sensitive_keyword_clause() if sensitive else general_keyword_clause()
        )
    vez: dict[str, int] = {}
    for pais, n in session.execute(stmt.group_by(CollectRun.country)):
        c = normalize_country(pais)
        vez[c] = vez.get(c, 0) + int(n)
    return vez


def _sensitive_runs_today(session: Session, now: datetime) -> dict[tuple[str, str], int]:
    """Coletas sensíveis de palavra-chave terminadas hoje (ok ou parcial) por (país, nicho)."""
    feitos: dict[tuple[str, str], int] = {}
    for pais, nicho, n in session.execute(
        select(CollectRun.country, Keyword.sens_niche, func.count())
        .join(Keyword, Keyword.id == CollectRun.keyword_id)
        .where(
            CollectRun.status.in_(("ok", "partial")),
            _today_clause(now),
            sensitive_keyword_clause(),
        )
        .group_by(CollectRun.country, Keyword.sens_niche)
    ):
        chave = (normalize_country(pais), nicho)
        feitos[chave] = feitos.get(chave, 0) + int(n)
    return feitos


# --------------------------------------------------------------------------- plano sensível


@dataclass
class SensitivePlan:
    """O que a coleta sensível vai usar hoje, por grupo de mercado.

    `need(g)` = o menor entre a fatia e (lido hoje + na fila + o que ainda vence hoje). A coleta
    geral fica com o orçamento menos `total_need`, ou seja, a fatia que a sensível não vai usar
    volta para a geral. `reserve` é a parte de `need` ainda não lida nem enfileirada: fica
    guardada no orçamento global, como a reserva do piso por país.
    """

    slices: dict[str, int]
    used: dict[str, int] = field(default_factory=lambda: dict.fromkeys(GROUPS, 0))
    queued: dict[str, int] = field(default_factory=lambda: dict.fromkeys(GROUPS, 0))
    demand: dict[str, int] = field(default_factory=lambda: dict.fromkeys(GROUPS, 0))
    # piso: (país, palavras candidatas na ordem de preferência), ainda sem coleta hoje
    floor: list[tuple[str, list[Keyword]]] = field(default_factory=list)
    runs: dict[tuple[str, str], int] = field(default_factory=dict)

    def need(self, group: str) -> int:
        return max(
            0, min(self.slices[group], self.used[group] + self.queued[group] + self.demand[group])
        )

    def left(self, group: str) -> int:
        return self.slices[group] - self.used[group] - self.queued[group]

    @property
    def total_need(self) -> int:
        return sum(self.need(g) for g in GROUPS)

    @property
    def reserve(self) -> int:
        return sum(
            max(0, self.need(g) - self.used[g] - self.queued[g]) for g in GROUPS
        )


def _sensitive_floor(
    session: Session, now: datetime, cfg: dict, feitos: set[tuple[str, str]]
) -> list[tuple[str, list[Keyword]]]:
    """Vagas do piso sensível que ainda não foram cumpridas hoje.

    BR e US (`floor_by_niche_countries`): uma vaga por nicho prioritário. Demais países de
    `sensitive_countries` (com `floor_rotating`): uma vaga por dia, começando por um nicho que
    muda a cada dia e país (`(dia + posição) % nichos`); se o país não tem palavra nesse nicho,
    vale o seguinte. Cada vaga traz as palavras candidatas da mais atrasada para a menos
    atrasada, vencidas ou não (o piso não espera a palavra vencer).
    """
    prio: list[str] = cfg["priority"]
    paises: list[str] = cfg["countries"]
    if not prio or not paises:
        return []
    fixos = {
        normalize_country(c)
        for c in (cfg.get("floor_by_niche_countries") or [])
        if isinstance(c, str)
    }
    rodizio = bool(cfg.get("floor_rotating", True))
    candidatas = (
        session.execute(
            select(Keyword)
            .where(
                Keyword.active.is_(True),
                sensitive_keyword_clause(),
                Keyword.country.in_(paises),
                Keyword.sens_niche.in_(prio),
                keyword_available_clause(now, cfg),
            )
            .order_by(
                Keyword.last_run_at.asc().nulls_first(),
                Keyword.next_run_at.asc().nulls_first(),
                Keyword.id,
            )
        )
        .scalars()
        .all()
    )
    por: dict[tuple[str, str], list[Keyword]] = {}
    for kw in candidatas:
        por.setdefault((normalize_country(kw.country), kw.sens_niche or ""), []).append(kw)
    dia = local_day(now).toordinal()
    vagas: list[tuple[str, list[Keyword]]] = []
    for idx, pais in enumerate(paises):
        if pais in fixos:
            for nicho in prio:
                if (pais, nicho) not in feitos and por.get((pais, nicho)):
                    vagas.append((pais, list(por[(pais, nicho)])))
        elif rodizio:
            if any((pais, n) in feitos for n in prio):
                continue
            k = (dia + idx) % len(prio)
            lista = [kw for n in prio[k:] + prio[:k] for kw in por.get((pais, n), [])]
            if lista:
                vagas.append((pais, lista))
    return vagas


def sensitive_plan(
    session: Session,
    now: datetime,
    cfg: dict | None = None,
    fila: list[QueuedCollect] | None = None,
    fila_paginas: list[QueuedCollect] | None = None,
) -> SensitivePlan:
    """Monta o `SensitivePlan` do dia (fatias, uso, fila, demanda e vagas do piso)."""
    cfg = cfg if cfg is not None else get_sensitive_config(session)
    plano = SensitivePlan(sensitive_budgets(session, cfg))
    if sum(plano.slices.values()) <= 0:
        return plano
    fila = _queued_keywords(session) if fila is None else fila
    fila_paginas = _queued_sensitive_pages(session) if fila_paginas is None else fila_paginas
    plano.used = market_usage_today(session, now, sensitive=True)
    paginas_usadas = _sensitive_page_usage_today(session, now)
    paginas_fila = dict.fromkeys(GROUPS, 0)
    for q in fila:
        if q.sensitive:
            plano.queued[group_of(q.country)] += q.cost
    for q in fila_paginas:
        plano.queued[group_of(q.country)] += q.cost
        paginas_fila[group_of(q.country)] += q.cost

    fim = _end_of_day(now)
    paises = cfg["countries"]
    if paises:
        for pais, max_ads in session.execute(
            select(Keyword.country, Keyword.max_ads).where(
                Keyword.active.is_(True),
                sensitive_keyword_clause(),
                Keyword.country.in_(paises),
                or_(Keyword.next_run_at.is_(None), Keyword.next_run_at < fim),
                keyword_available_clause(now, cfg),
            )
        ):
            plano.demand[group_of(pais)] += int(max_ads or 0)

    # piso: vaga cuja palavra preferida ainda não vence hoje também conta na demanda
    plano.runs = _sensitive_runs_today(session, now)
    feitos = set(plano.runs) | {(q.country, q.niche or "") for q in fila if q.sensitive}
    plano.floor = _sensitive_floor(session, now, cfg, feitos)
    teto_piso = sensitive_int(cfg, "floor_max_ads", 1)
    for pais, lista in plano.floor:
        kw = lista[0]
        if kw.next_run_at is not None and _aware(kw.next_run_at) >= fim:
            plano.demand[group_of(pais)] += job_max_ads(kw.max_ads, teto_piso)

    # páginas da bola de neve que vencem hoje, até metade da fatia do grupo
    paginas = session.execute(
        select(Page.id, Page.home_country).where(
            sensitive_page_clause(),
            or_(Page.next_collect_at.is_(None), Page.next_collect_at < fim),
        )
    ).all()
    if paginas:
        custos = sensitive_page_max_ads_many(session, [p.id for p in paginas])
        por_grupo = dict.fromkeys(GROUPS, 0)
        for pid, pais in paginas:
            por_grupo[group_of(pais or "BR")] += custos[pid]
        for g in GROUPS:
            teto = int(plano.slices[g] * SENSITIVE_PAGE_SHARE) - paginas_usadas[g] - paginas_fila[g]
            plano.demand[g] += max(0, min(por_grupo[g], teto))
    return plano


def _enqueue_sensitive_keywords(
    session: Session,
    now: datetime,
    cfg: dict,
    plano: SensitivePlan,
    fila: list[QueuedCollect],
    saldo: int,
    *,
    manual: bool = False,
) -> tuple[int, int]:
    """Enfileira a coleta sensível de palavras-chave. Devolve (tarefas, saldo global restante).

    1. Piso (antes de tudo, prioridade `PRIORITY_KEYWORD_FLOOR`, teto `floor_max_ads` na
       tarefa): uma palavra por vaga de `_sensitive_floor`. Entra enquanto o saldo global não
       ficou negativo e o grupo tem fatia sensível.
    2. Fatias: as palavras sensíveis vencidas dos países de `sensitive_countries`, em rodízio
       por país (menos vezes hoje primeiro; no empate, a mais atrasada; país de
       `focus_countries` recebe `FOCUS_FACTOR` coletas para cada uma dos outros), enquanto sobra
       fatia no grupo e saldo global (estouro máximo de um `max_ads`).
    Palavra podada (`auto_paused_at`) só volta depois de `prune_retry_days`.
    """
    teto_piso = sensitive_int(cfg, "floor_max_ads", 1)
    vez: dict[str, int] = {}
    for (pais, _), qtd in plano.runs.items():
        vez[pais] = vez.get(pais, 0) + qtd
    for q in fila:
        if q.sensitive:
            vez[q.country] = vez.get(q.country, 0) + 1

    def _enfileira(kw: Keyword, pais: str, prioridade: int, teto: int | None = None) -> bool:
        nonlocal saldo
        payload: dict = {"keyword_id": kw.id}
        if teto:
            payload["max_ads"] = teto
        if manual:
            payload["manual"] = True
        job = queue.enqueue(
            session, QUEUE_COLLECT, "collect_keyword", payload,
            dedupe_key=f"collect_keyword:{kw.id}", priority=prioridade,
        )
        if job is None:
            return False
        kw.next_run_at = now + timedelta(hours=kw.interval_h)
        custo = job_max_ads(kw.max_ads, teto)
        plano.queued[group_of(pais)] += custo
        saldo -= custo
        vez[pais] = vez.get(pais, 0) + 1
        return True

    n = 0
    # 1) piso sensível
    for pais, lista in plano.floor:
        if saldo < 0:
            break
        if plano.slices[group_of(pais)] <= 0:
            continue
        for kw in lista:
            if _enfileira(kw, pais, PRIORITY_KEYWORD_FLOOR, teto_piso):
                n += 1
                break

    # 2) fatias por grupo, em rodízio por país
    paises = cfg["countries"]
    if not paises:
        return n, saldo
    alvos = (
        session.execute(
            select(Keyword)
            .where(
                Keyword.active.is_(True),
                sensitive_keyword_clause(),
                Keyword.country.in_(paises),
                or_(Keyword.next_run_at.is_(None), Keyword.next_run_at <= now),
                keyword_available_clause(now, cfg),
            )
            .order_by(
                Keyword.last_run_at.asc().nulls_first(),
                Keyword.next_run_at.asc().nulls_first(),
                Keyword.id,
            )
        )
        .scalars()
        .all()
    )
    ordem = {kw.id: i for i, kw in enumerate(alvos)}
    por_pais: dict[str, list[Keyword]] = {}
    for kw in alvos:
        por_pais.setdefault(normalize_country(kw.country), []).append(kw)
    foco = {
        normalize_country(c) for c in (cfg.get("focus_countries") or []) if isinstance(c, str)
    }

    def _turno(c: str) -> tuple[float, int]:
        # país em foco "gasta" um terço de vez por coleta: recebe três para cada uma dos outros
        return (vez.get(c, 0) / (FOCUS_FACTOR if c in foco else 1), ordem[por_pais[c][0].id])

    while por_pais:
        pais = min(por_pais, key=_turno)
        if plano.left(group_of(pais)) <= 0 or saldo <= 0:
            del por_pais[pais]  # fatia do grupo (ou orçamento) gasta: esperam o próximo tick
            continue
        kw = por_pais[pais].pop(0)
        if not por_pais[pais]:
            del por_pais[pais]
        if _enfileira(kw, pais, PRIORITY_KEYWORD):
            n += 1
    return n, saldo


def _enqueue_sensitive_pages(session: Session, now: datetime, *, manual: bool = False) -> int:
    """Páginas vencidas da bola de neve sensível, até metade da fatia sensível do grupo.

    Maior `sens_ads` primeiro. Cada página custa o seu `sensitive_page_max_ads`; entra enquanto
    o grupo não passou da metade da fatia (contando o lido hoje e a fila), nem da fatia inteira
    (palavras + páginas), e o saldo global é positivo.
    """
    cfg = get_sensitive_config(session)
    if not cfg["enabled"]:
        return 0
    alvos = (
        session.execute(
            select(Page)
            .where(
                sensitive_page_clause(),
                or_(Page.next_collect_at.is_(None), Page.next_collect_at <= now),
            )
            .order_by(Page.sens_ads.desc(), Page.priority.desc(), Page.id)
        )
        .scalars()
        .all()
    )
    if not alvos:
        return 0
    fatias = sensitive_budgets(session, cfg)
    uso_total = market_usage_today(session, now, sensitive=True)
    uso_paginas = _sensitive_page_usage_today(session, now)
    fila = _queued_keywords(session)
    fila_paginas = _queued_sensitive_pages(session)
    for q in fila:
        if q.sensitive:
            uso_total[group_of(q.country)] += q.cost
    for q in fila_paginas:
        uso_total[group_of(q.country)] += q.cost
        uso_paginas[group_of(q.country)] += q.cost
    saldo = (
        get_daily_budget(session)
        - ads_seen_today(session, now)
        - sum(q.cost for q in fila)
        - sum(q.cost for q in fila_paginas)
    )
    custos = sensitive_page_max_ads_many(session, [pg.id for pg in alvos])
    n = 0
    for pg in alvos:
        if saldo <= 0:
            break
        g = group_of(pg.home_country or "BR")
        if (
            uso_paginas[g] >= int(fatias[g] * SENSITIVE_PAGE_SHARE)
            or uso_total[g] >= fatias[g]
        ):
            continue
        payload: dict = {"page_id": pg.id}
        if manual:
            payload["manual"] = True
        job = queue.enqueue(
            session, QUEUE_COLLECT, "collect_page", payload,
            dedupe_key=f"collect_page:{pg.id}", priority=PRIORITY_PAGE_AUTO,
        )
        if job is None:
            continue
        pg.next_collect_at = now + timedelta(hours=pg.collect_interval_h)
        custo = custos[pg.id]
        uso_paginas[g] += custo
        uso_total[g] += custo
        saldo -= custo
        n += 1
    return n


# --------------------------------------------------------------------------- reconferência

RECHECK_PER_DAY_KEY = "recheck_pages_per_day"
RECHECK_PER_DAY_DEFAULT = 25  # 0 desliga
RECHECK_STALE_DAYS = 3  # anúncio "ativo" sem ser visto há mais que isto pede reconferência
RECHECK_EVERY_DAYS = 3  # a mesma página não é reconferida de novo antes disto
RECHECK_MAX_ADS = 150  # teto de anúncios lidos por página reconferida
# Ordem dos candidatos: a mesma ideia da nota de "Para modelar" (`api/routes/modelable.py`), só
# com o que está na tabela de criativos: nota × 0,35 + selo + vídeo arquivado.
_RECHECK_SELO = {"campeao": 15, "ascensao": 10, "validado": 6}
_RECHECK_VIDEO = 8


def recheck_pages_per_day(session: Session) -> int:
    valor = get_setting(session, RECHECK_PER_DAY_KEY, RECHECK_PER_DAY_DEFAULT)
    try:
        return max(0, int(valor))
    except (TypeError, ValueError):
        return RECHECK_PER_DAY_DEFAULT


def _recheck_jobs_today(session: Session, now: datetime) -> int:
    tz = get_tz()
    inicio, fim = _day_bounds(local_day(now, tz), tz)
    return int(
        session.scalar(
            select(func.count())
            .select_from(Job)
            .where(
                Job.kind == "collect_page",
                Job.payload["recheck"].as_boolean().is_(True),
                Job.created_at >= inicio,
                Job.created_at < fim,
            )
        )
        or 0
    )


def _enqueue_recheck_pages(session: Session, now: datetime, *, manual: bool = False) -> int:
    """Reconfere as páginas dos melhores anúncios que a coleta não vê há dias.

    `creatives.is_active` só vira falso quando a página passa por uma coleta completa; as páginas
    fora do acompanhamento nunca passam, e o anúncio fica "ativo" para sempre. Aqui entram, por
    dia, até `recheck_pages_per_day` páginas: as donas dos anúncios ativos e qualificados de maior
    nota que não são vistos há `RECHECK_STALE_DAYS` dias, uma vez a cada `RECHECK_EVERY_DAYS`.
    A coleta lê no país da página, ou no primeiro país do anúncio quando ele não roda lá.
    Anúncio visto volta a contar como confirmado; anúncio que sumiu numa coleta completa é
    pausado pela prova de pausa.
    """
    teto = recheck_pages_per_day(session)
    if teto <= 0:
        return 0
    restante = teto - _recheck_jobs_today(session, now)
    if restante <= 0:
        return 0
    velho = now - timedelta(days=RECHECK_STALE_DAYS)
    nota = (
        Creative.score * 0.35
        + case(_RECHECK_SELO, value=Creative.badge, else_=0)
        + case((Creative.media_status == "full", _RECHECK_VIDEO), else_=0)
    )
    parados = (
        Creative.is_active.is_(True),
        Creative.qualified.is_(True),
        Creative.not_champion.is_(False),
        Creative.last_seen_at < velho,
    )
    lida_ha_pouco = exists().where(
        CollectRun.page_id == Creative.page_id,
        CollectRun.kind == "page",
        CollectRun.started_at >= now - timedelta(days=RECHECK_EVERY_DAYS),
    )
    melhor = func.max(nota)
    alvos = session.execute(
        select(Creative.page_id, melhor)
        .where(*parados, ~lida_ha_pouco)
        .group_by(Creative.page_id)
        .order_by(melhor.desc(), Creative.page_id)
        .limit(restante)
    ).all()
    n = 0
    for page_id, _nota in alvos:
        pg = session.get(Page, page_id)
        if pg is None:
            continue
        payload: dict = {"page_id": pg.id, "recheck": True}
        # o melhor anúncio parado da página não roda no país dela: lê no país do anúncio
        paises = session.execute(
            select(Creative.countries)
            .where(Creative.page_id == pg.id, *parados)
            .order_by(nota.desc(), Creative.id)
            .limit(1)
        ).scalar_one_or_none() or []
        casa = pg.home_country or "BR"
        if paises and casa not in paises:
            payload["country"] = paises[0]
        if manual:
            payload["manual"] = True
        job = queue.enqueue(
            session, QUEUE_COLLECT, "collect_page", payload,
            dedupe_key=f"collect_page:{pg.id}", priority=PRIORITY_PAGE_RECHECK,
        )
        if job is not None:
            n += 1
    if n:
        log.info("Agendador: %s página(s) do topo de 'Para modelar' para reconferir", n)
    return n


# --------------------------------------------------------------------------- coleta geral


def _floor_reserve(
    session: Session, now: datetime, vez: dict[str, int], limites: dict[str, int]
) -> int:
    """Anúncios guardados no orçamento global para o piso dos países que ainda vão vencer hoje.

    País ativo (grupo com peso > 0) sem nenhuma vez hoje e com palavra (da coleta geral) que
    vence até o fim do dia civil: reserva o `max_ads` da sua palavra que vence primeiro. Assim as
    demais palavras (e as páginas) não gastam o orçamento do dia antes de esse país ter a sua
    coleta.
    """
    fim = _end_of_day(now)
    reserva: dict[str, int] = {}
    for pais, max_ads in session.execute(
        select(Keyword.country, Keyword.max_ads)
        .where(
            Keyword.active.is_(True),
            general_keyword_clause(),
            or_(Keyword.next_run_at.is_(None), Keyword.next_run_at < fim),
        )
        .order_by(Keyword.next_run_at.asc().nulls_first(), Keyword.id)
    ):
        c = normalize_country(pais)
        if c in reserva or vez.get(c, 0) > 0 or limites[group_of(c)] <= 0:
            continue
        reserva[c] = int(max_ads or 0)
    return sum(reserva.values())


def _enqueue_keywords(
    session: Session, now: datetime, *, manual: bool = False
) -> tuple[int, int]:
    """Enfileira as palavras-chave vencidas: coleta sensível, depois piso e fatias da geral.

    Devolve (tarefas enfileiradas, anúncios ainda reservados: piso da geral + parte da coleta
    sensível ainda não usada). `manual=True` marca as tarefas como manuais (o worker ignora
    janela e orçamento, só respeita a pausa).

    0. Coleta sensível (`_enqueue_sensitive_keywords`), se ligada. A geral fica com o orçamento
       menos o que a sensível vai usar hoje (`SensitivePlan.total_need`); o resto da fatia
       sensível que ainda não foi lido nem enfileirado entra na reserva.
    1. Piso de um por país (antes das fatias da geral): cada país ativo (grupo com peso > 0) que
       ainda não teve nenhuma vez hoje na geral (coleta ok/parcial ou tarefa na fila) recebe
       UMA palavra, a mais atrasada, com prioridade `PRIORITY_KEYWORD_FLOOR` (roda antes das
       páginas e das outras palavras). Entra mesmo com a fatia do grupo gasta, mas só enquanto o
       orçamento global não passou do limite (estouro máximo de um `max_ads`). Debita a fatia
       do grupo e o orçamento global. Antes de 12/10/2026 o piso era decidido DEPOIS do portão
       global: num dia em que páginas e outras palavras gastavam os 15 000 primeiro, PE/AR/MX
       ficavam sem coleta.
    2. Reserva: país sem vez hoje cuja palavra só vence mais tarde no dia tem o seu `max_ads`
       guardado no orçamento global (`_floor_reserve`).
    3. Fatias: o resto vai em rodízio por país (quem tem MENOS vezes hoje primeiro; no empate, a
       palavra mais "atrasada": nunca rodou, depois quem rodou há mais tempo, `next_run_at`, id),
       enquanto sobra saldo na fatia do grupo E no orçamento global menos a reserva (estouro
       máximo de um `max_ads`, como antes).
    Palavras sensíveis (não manuais) nunca entram na geral; com a coleta sensível desligada
    elas simplesmente esperam.
    """
    cfg = get_sensitive_config(session)
    orcamento = get_daily_budget(session)
    fila = _queued_keywords(session)
    fila_paginas = _queued_sensitive_pages(session) if cfg["enabled"] else []
    saldo = (
        orcamento
        - ads_seen_today(session, now)
        - sum(q.cost for q in fila)
        - sum(q.cost for q in fila_paginas)
    )

    n = 0
    plano: SensitivePlan | None = None
    if cfg["enabled"]:
        plano = sensitive_plan(session, now, cfg, fila, fila_paginas)
        if sum(plano.slices.values()) > 0:
            n_s, saldo = _enqueue_sensitive_keywords(
                session, now, cfg, plano, fila, saldo, manual=manual
            )
            n += n_s
            if n_s:  # refaz o plano com as tarefas novas na fila
                session.flush()
                fila = _queued_keywords(session)
                plano = sensitive_plan(session, now, cfg, fila, fila_paginas)
    reserva_sensivel = plano.reserve if plano is not None else 0
    parte_geral = orcamento - (plano.total_need if plano is not None else 0)

    limites = market_budgets(session, parte_geral)
    resta = {
        g: limites[g] - u for g, u in market_usage_today(session, now, sensitive=False).items()
    }
    vez = _keyword_runs_today(session, now, sensitive=False)
    for q in fila:
        if q.sensitive:
            continue
        resta[group_of(q.country)] -= q.cost
        vez[q.country] = vez.get(q.country, 0) + 1

    alvos = (
        session.execute(
            select(Keyword)
            .where(
                Keyword.active.is_(True),
                general_keyword_clause(),
                or_(Keyword.next_run_at.is_(None), Keyword.next_run_at <= now),
            )
            .order_by(
                Keyword.last_run_at.asc().nulls_first(),
                Keyword.next_run_at.asc().nulls_first(),
                Keyword.id,
            )
        )
        .scalars()
        .all()
    )
    ordem = {kw.id: i for i, kw in enumerate(alvos)}
    por_pais: dict[str, list[Keyword]] = {}
    for kw in alvos:  # cada país mantém a ordem do rodízio das suas palavras
        por_pais.setdefault(normalize_country(kw.country), []).append(kw)

    def _enfileira(kw: Keyword, pais: str, prioridade: int) -> bool:
        nonlocal saldo
        payload: dict = {"keyword_id": kw.id}
        if manual:
            payload["manual"] = True
        job = queue.enqueue(
            session, QUEUE_COLLECT, "collect_keyword", payload,
            dedupe_key=f"collect_keyword:{kw.id}", priority=prioridade,
        )
        if job is None:
            return False
        # recuperação de atraso: conta a partir de agora, não da data perdida
        kw.next_run_at = now + timedelta(hours=kw.interval_h)
        custo = int(kw.max_ads or 0)
        resta[group_of(pais)] -= custo
        saldo -= custo
        vez[pais] = vez.get(pais, 0) + 1
        return True

    def _tira(pais: str) -> Keyword:
        kw = por_pais[pais].pop(0)
        if not por_pais[pais]:
            del por_pais[pais]
        return kw

    # 1) piso: uma palavra por país sem vez hoje, antes de qualquer outra
    sem_vez = sorted(
        (c for c in por_pais if vez.get(c, 0) == 0 and limites[group_of(c)] > 0),
        key=lambda c: ordem[por_pais[c][0].id],
    )
    for pais in sem_vez:
        if saldo < 0:  # orçamento global passou do limite: o piso também espera
            break
        if _enfileira(_tira(pais), pais, PRIORITY_KEYWORD_FLOOR):
            n += 1

    # 2) reserva para os países que só vencem mais tarde hoje (+ o que a sensível ainda vai usar)
    reserva = _floor_reserve(session, now, vez, limites) + reserva_sensivel

    # 3) fatias dos grupos, em rodízio por país
    while por_pais:
        pais = min(por_pais, key=lambda c: (vez.get(c, 0), ordem[por_pais[c][0].id]))
        if resta[group_of(pais)] <= 0 or saldo - reserva <= 0:
            # fatia do grupo (ou orçamento global) gasta: as palavras esperam, sem perder a vez
            # (continuam vencidas e voltam no próximo tick ou no dia seguinte)
            del por_pais[pais]
            continue
        # o estouro de um `max_ads` da geral nunca entra na parte da fatia sensível que ainda
        # vai ser usada hoje (sem isso, as palavras sensíveis que vencem à noite ficavam sem saldo)
        custo = int(por_pais[pais][0].max_ads or 0)
        if reserva_sensivel > 0 and saldo - custo < reserva_sensivel:
            del por_pais[pais]
            continue
        if _enfileira(_tira(pais), pais, PRIORITY_KEYWORD):
            n += 1
    return n, reserva


def _enqueue_pages(session: Session, now: datetime, *, manual: bool = False) -> int:
    """Páginas vencidas da coleta geral: `watch` e `auto` (as da bola de neve sensível não)."""
    alvos = (
        session.execute(
            select(Page)
            .where(
                Page.tracking != "none",
                or_(Page.tracking != "auto", Page.sens_promoted_at.is_(None)),
                or_(Page.next_collect_at.is_(None), Page.next_collect_at <= now),
            )
            # watch primeiro; entre as auto, maior nota primeiro (a fila desempata pelo id)
            .order_by((Page.tracking == "watch").desc(), Page.priority.desc(), Page.id)
        )
        .scalars()
        .all()
    )
    n = 0
    for pg in alvos:
        prioridade = PRIORITY_PAGE_WATCH if pg.tracking == "watch" else PRIORITY_PAGE_AUTO
        payload: dict = {"page_id": pg.id}
        if manual:
            payload["manual"] = True
        job = queue.enqueue(
            session, QUEUE_COLLECT, "collect_page", payload,
            dedupe_key=f"collect_page:{pg.id}", priority=prioridade,
        )
        if job is not None:
            pg.next_collect_at = now + timedelta(hours=pg.collect_interval_h)
            n += 1
    return n


def sensitive_sync_wanted(session: Session) -> bool:
    """A sincronização diária das palavras sensíveis só roda com a coleta sensível ligada e com
    léxico carregado (ou palavras que ela mesma criou)."""
    if not get_sensitive_config(session)["enabled"]:
        return False
    tem_lexico = session.execute(select(exists().where(LexiconTerm.id.is_not(None)))).scalar()
    if tem_lexico:
        return True
    return bool(
        session.execute(
            select(exists().where(Keyword.source.in_(("dicionario", "produto"))))
        ).scalar()
    )


def run_daily_tasks(session: Session, now: datetime | None = None) -> int:
    """Enfileira as tarefas diárias, uma vez por dia civil (fuso do sistema). Devolve quantas.

    Hoje: `rollup_day` de ontem (fecha o dia) e de hoje, `revalidate_landings` (fila `enrich`),
    a prova de loja `store_catalog_sync` e `tranco_sync` (fila `enrich`, plano v6, E5),
    `cleanup_media` (fila `media`), `cleanup_ops` (fila `ops`) e, com a coleta sensível ligada e
    léxico carregado, `sensitive_keywords_sync` (fila `ops`), `rollup_concepts` (fila `compute`) e,
    com 7 dias ou mais desde a última, `mine_lexicon` (fila `compute`), todas com dedupe por dia.
    O dia só é marcado como feito em `daily_tasks_last_run` depois de enfileirar, e um PC desligado
    por vários dias gera uma rodada só (recuperação de atraso, RF-109). Não faz commit.
    """
    agora = _aware(now or utcnow())
    hoje = local_day(agora)
    if get_setting(session, DAILY_LAST_RUN_KEY) == hoje.isoformat():
        return 0
    n = 0
    for dia in (hoje - timedelta(days=1), hoje):
        job = queue.enqueue(
            session, QUEUE_COMPUTE, "rollup_day", {"day": dia.isoformat()},
            dedupe_key=f"rollup_day:{dia.isoformat()}", priority=PRIORITY_DAILY,
        )
        if job is not None:
            n += 1
    for fila, tipo in ((QUEUE_ENRICH, "revalidate_landings"), (QUEUE_MEDIA, "cleanup_media")):
        job = queue.enqueue(
            session, fila, tipo, {},
            dedupe_key=f"{tipo}:{hoje.isoformat()}", priority=PRIORITY_DAILY,
        )
        if job is not None:
            n += 1
    # prova de loja (plano v6, E5): catálogo Shopify e lista Tranco, na fila enrich
    for tipo in ("store_catalog_sync", "tranco_sync"):
        job = queue.enqueue(
            session, QUEUE_ENRICH, tipo, {"day": hoje.isoformat()},
            dedupe_key=f"{tipo}:{hoje.isoformat()}", priority=PRIORITY_DAILY,
        )
        if job is not None:
            n += 1
    job = queue.enqueue(
        session, QUEUE_OPS, "cleanup_ops", {},
        dedupe_key=f"cleanup_ops:{hoje.isoformat()}", priority=PRIORITY_DAILY,
    )
    if job is not None:
        n += 1
    # palavras dos nichos sensíveis (plano v5): só com a coleta sensível ligada e léxico carregado
    if sensitive_sync_wanted(session):
        job = queue.enqueue(
            session, QUEUE_OPS, "sensitive_keywords_sync", {},
            dedupe_key=f"sensitive_keywords_sync:{hoje.isoformat()}", priority=PRIORITY_DAILY,
        )
        if job is not None:
            n += 1
    # reenvio dos duvidosos sem resposta à IA (plano v5, N1b): só com a IA dos sensíveis ligada
    from adspy.lexicon.backfill import enqueue_ai_backfill

    if enqueue_ai_backfill(session, hoje) is not None:
        n += 1
    # produtos digitais (plano v7): criativos novos todo dia; na segunda-feira, o acervo inteiro
    # (um criativo antigo pode ter ganhado página de venda ou classificação sensível depois)
    from adspy.digital.tasks import enqueue_digital_classify

    if enqueue_digital_classify(session, full=hoje.weekday() == 0) is not None:
        n += 1
    # conceitos Lá fora × Brasil todo dia; mineração do léxico 1 vez por semana (plano v5, N4)
    job = queue.enqueue(
        session, QUEUE_COMPUTE, "rollup_concepts", {},
        dedupe_key=f"rollup_concepts:{hoje.isoformat()}", priority=PRIORITY_DAILY,
    )
    if job is not None:
        n += 1
    ultima = get_setting(session, "lexicon_mine_last_run")
    if not ultima or (hoje - date.fromisoformat(str(ultima))).days >= 7:
        job = queue.enqueue(
            session, QUEUE_COMPUTE, "mine_lexicon", {},
            dedupe_key=f"mine_lexicon:{hoje.isoformat()}", priority=PRIORITY_DAILY,
        )
        if job is not None:
            n += 1
    set_setting(session, DAILY_LAST_RUN_KEY, hoje.isoformat())
    log.info("Agendador: tarefas diárias de %s enfileiradas (%s)", hoje, n)
    return n


def _minutes_of(texto: object, padrao: str) -> int:
    """Minutos desde 00:00 de um "HH:MM" guardado em `settings`; texto inválido usa o padrão."""
    try:
        return _parse_hhmm(str(texto))
    except ValueError:
        log.warning("Horário inválido em settings: %r; usando %s", texto, padrao)
        return _parse_hhmm(padrao)


def run_timed_tasks(session: Session, now: datetime | None = None) -> int:
    """Enfileira (fila `ops`) o resumo diário e o backup, uma vez por dia civil. Devolve quantas.

    O resumo só entra com SMTP configurado. Cada tarefa roda quando o horário configurado
    (`digest_time`, `backup_time`) já passou no dia de hoje e ainda não foi enfileirada hoje
    (`<tarefa>_last_run`); com o PC desligado na hora, ela roda assim que o agendador voltar.
    `backup_time` vazio = backup automático desligado (decisão do usuário em 18/10/2026: nada
    guardado em disco além do que a esteira precisa; o botão de backup manual continua).
    Não faz commit.
    """
    agora = _aware(now or utcnow())
    hoje = local_day(agora).isoformat()
    local = agora.astimezone(get_tz())
    minuto = local.hour * 60 + local.minute
    n = 0
    for tipo, chave, padrao, precisa_smtp in (
        ("send_digest", "digest_time", DIGEST_TIME_DEFAULT, True),
        ("backup_db", "backup_time", BACKUP_TIME_DEFAULT, False),
    ):
        if precisa_smtp and not settings.smtp_enabled:
            continue
        if get_setting(session, f"{tipo}_last_run") == hoje:
            continue
        horario = get_setting(session, chave, padrao)
        if tipo == "backup_db" and isinstance(horario, str) and not horario.strip():
            continue  # backup automático desligado
        if minuto < _minutes_of(horario, padrao):
            continue
        job = queue.enqueue(
            session, QUEUE_OPS, tipo, {}, dedupe_key=f"{tipo}:{hoje}", priority=PRIORITY_DAILY,
        )
        set_setting(session, f"{tipo}_last_run", hoje)
        if job is not None:
            n += 1
            log.info("Agendador: tarefa %s de %s enfileirada", tipo, hoje)
    return n


def run_hourly_rollup(session: Session, now: datetime | None = None) -> int:
    """Enfileira `rollup_day` do dia corrente se faz 60 min ou mais desde o último. Devolve 0 ou 1.

    Usa o mesmo dedupe das tarefas diárias (`rollup_day:<dia>`): se já há um pendente, não
    duplica (e o relógio avança mesmo assim). Não faz commit.
    """
    agora = _aware(now or utcnow())
    ultimo = get_setting(session, HOURLY_ROLLUP_KEY)
    if isinstance(ultimo, str):
        try:
            if agora - _aware(datetime.fromisoformat(ultimo)) < HOURLY_ROLLUP_EVERY:
                return 0
        except ValueError:
            log.warning("Valor inválido em %s: %r", HOURLY_ROLLUP_KEY, ultimo)
    dia = local_day(agora).isoformat()
    job = queue.enqueue(
        session, QUEUE_COMPUTE, "rollup_day", {"day": dia},
        dedupe_key=f"rollup_day:{dia}", priority=PRIORITY_DAILY,
    )
    set_setting(session, HOURLY_ROLLUP_KEY, agora.isoformat())
    return 0 if job is None else 1


def tick(
    session: Session,
    now: datetime | None = None,
    *,
    daily: bool | None = None,
    manual: bool = False,
) -> TickResult:
    """Enfileira uma coleta por alvo vencido, respeitando pausa, janela e orçamento.

    Também enfileira as tarefas diárias (`run_daily_tasks`). `daily=None` liga isso só na
    execução real (sem `now`); testes que passam `now` ficam sem tarefas diárias, a menos que
    peçam `daily=True`. Não faz commit (o worker confirma).

    `manual=True` (varredura pedida pelo usuário, ex.: ao abrir o app): ignora a janela de
    coleta e as tarefas saem marcadas como manuais; a pausa por bloqueio e o rodízio de
    orçamento por país continuam valendo.
    """
    agora = _aware(now or utcnow())
    resultado = TickResult()
    if daily if daily is not None else now is None:
        resultado.daily = run_daily_tasks(session, agora)
        resultado.hourly = run_hourly_rollup(session, agora)
        resultado.timed = run_timed_tasks(session, agora)

    motivo = collect_gate(session, agora, manual=manual)
    if motivo is not None:
        resultado.skipped = motivo
        log.debug("Agendador: nada enfileirado (%s)", motivo)
        return resultado

    # reconferência do topo de "Para modelar": poucas páginas por dia, antes de tudo
    resultado.pages = _enqueue_recheck_pages(session, agora, manual=manual)
    # bola de neve sensível: tem teto próprio (metade da fatia sensível do grupo)
    resultado.pages += _enqueue_sensitive_pages(session, agora, manual=manual)
    resultado.keywords, reserva = _enqueue_keywords(session, agora, manual=manual)
    # páginas da geral só enquanto sobra orçamento além do reservado (piso dos países e a parte
    # da coleta sensível que ainda não rodou)
    if ads_seen_today(session, agora) + reserva < get_daily_budget(session):
        resultado.pages += _enqueue_pages(session, agora, manual=manual)
    session.flush()
    if resultado.total:
        log.info(
            "Agendador: %s palavra(s)-chave e %s página(s) enfileiradas",
            resultado.keywords, resultado.pages,
        )
    return resultado
