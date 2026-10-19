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
  estatísticas e a temperatura refletirem as coletas feitas durante o dia.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta, timezone, tzinfo

from sqlalchemy import func, or_, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from adspy.config import settings
from adspy.jobs import queue
from adspy.markets import DEFAULT_MARKET_WEIGHTS, GROUPS, group_of, normalize_country
from adspy.models import CollectRun, Job, Keyword, Page, Setting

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


def market_budgets(session: Session) -> dict[str, int]:
    """Anúncios por dia que cada grupo pode ler: orçamento diário × peso ÷ soma dos pesos."""
    pesos = get_market_weights(session)
    total = sum(pesos.values())
    orcamento = get_daily_budget(session)
    if total <= 0:  # tudo zerado: divide por igual em vez de parar a coleta
        return {g: orcamento // len(GROUPS) for g in GROUPS}
    return {g: int(orcamento * pesos[g] / total) for g in GROUPS}


def market_usage_today(session: Session, now: datetime | None = None) -> dict[str, int]:
    """Anúncios lidos hoje pelas coletas de palavra-chave, somados por grupo de mercado."""
    tz = get_tz()
    inicio, fim = _day_bounds(local_day(now, tz), tz)
    uso = dict.fromkeys(GROUPS, 0)
    for pais, lidos in session.execute(
        select(CollectRun.country, func.coalesce(func.sum(CollectRun.ads_seen), 0))
        .where(
            CollectRun.keyword_id.is_not(None),
            CollectRun.started_at >= inicio,
            CollectRun.started_at < fim,
        )
        .group_by(CollectRun.country)
    ):
        uso[group_of(pais)] += int(lidos)
    return uso


def _queued_keywords(session: Session) -> list[tuple[str, int]]:
    """(país, max_ads) de cada tarefa de palavra-chave que ainda está na fila ou rodando."""
    ids = [
        int(v)
        for v in session.execute(
            select(Job.payload["keyword_id"].as_string()).where(
                Job.kind == "collect_keyword", Job.status.in_(("pending", "running"))
            )
        ).scalars()
        if v and str(v).isdigit()
    ]
    if not ids:
        return []
    por_id = {
        kid: (normalize_country(pais), int(max_ads or 0))
        for kid, pais, max_ads in session.execute(
            select(Keyword.id, Keyword.country, Keyword.max_ads).where(Keyword.id.in_(ids))
        )
    }
    return [por_id[i] for i in ids if i in por_id]


def _keyword_runs_today(session: Session, now: datetime) -> dict[str, int]:
    """Coletas de palavra-chave que terminaram hoje (ok ou parcial), contadas por país."""
    tz = get_tz()
    inicio, fim = _day_bounds(local_day(now, tz), tz)
    vez: dict[str, int] = {}
    for pais, n in session.execute(
        select(CollectRun.country, func.count())
        .where(
            CollectRun.keyword_id.is_not(None),
            CollectRun.status.in_(("ok", "partial")),
            CollectRun.started_at >= inicio,
            CollectRun.started_at < fim,
        )
        .group_by(CollectRun.country)
    ):
        c = normalize_country(pais)
        vez[c] = vez.get(c, 0) + int(n)
    return vez


def _floor_reserve(
    session: Session, now: datetime, vez: dict[str, int], limites: dict[str, int]
) -> int:
    """Anúncios guardados no orçamento global para o piso dos países que ainda vão vencer hoje.

    País ativo (grupo com peso > 0) sem nenhuma vez hoje e com palavra que vence até o fim do dia
    civil: reserva o `max_ads` da sua palavra que vence primeiro. Assim as demais palavras (e as
    páginas) não gastam o orçamento do dia antes de esse país ter a sua coleta.
    """
    tz = get_tz()
    _, fim = _day_bounds(local_day(now, tz), tz)
    reserva: dict[str, int] = {}
    for pais, max_ads in session.execute(
        select(Keyword.country, Keyword.max_ads)
        .where(
            Keyword.active.is_(True),
            or_(Keyword.next_run_at.is_(None), Keyword.next_run_at < fim),
        )
        .order_by(Keyword.next_run_at.asc().nulls_first(), Keyword.id)
    ):
        c = normalize_country(pais)
        if c in reserva or vez.get(c, 0) > 0 or limites[group_of(c)] <= 0:
            continue
        reserva[c] = int(max_ads or 0)
    return sum(reserva.values())


def _global_left(session: Session, now: datetime, fila: list[tuple[str, int]]) -> int:
    """Saldo do orçamento diário global: orçamento − lidos hoje − `max_ads` das tarefas na fila."""
    return get_daily_budget(session) - ads_seen_today(session, now) - sum(m for _, m in fila)


def _enqueue_keywords(
    session: Session, now: datetime, *, manual: bool = False
) -> tuple[int, int]:
    """Enfileira as palavras-chave vencidas: primeiro o piso por país, depois as fatias dos grupos.

    Devolve (tarefas enfileiradas, anúncios ainda reservados para o piso). `manual=True` marca
    as tarefas como manuais (o worker ignora janela e orçamento, só respeita a pausa).

    1. Piso de um por país (passo 1, antes de tudo): cada país ativo (grupo com peso > 0) que
       ainda não teve nenhuma vez hoje (coleta ok/parcial ou tarefa na fila) recebe UMA palavra,
       a mais atrasada, com prioridade `PRIORITY_KEYWORD_FLOOR` (roda antes das páginas e das
       outras palavras). Entra mesmo com a fatia do grupo gasta, mas só enquanto o orçamento
       global não passou do limite (estouro máximo de um `max_ads`). Debita a fatia do grupo e o
       orçamento global. Antes de 12/10/2026 o piso era decidido DEPOIS do portão global: num dia
       em que páginas e outras palavras gastavam os 15 000 primeiro, PE/AR/MX ficavam sem coleta.
    2. Reserva: país sem vez hoje cuja palavra só vence mais tarde no dia tem o seu `max_ads`
       guardado no orçamento global (`_floor_reserve`).
    3. Fatias: o resto vai em rodízio por país (quem tem MENOS vezes hoje primeiro; no empate, a
       palavra mais "atrasada": nunca rodou, depois quem rodou há mais tempo, `next_run_at`, id),
       enquanto sobra saldo na fatia do grupo E no orçamento global menos a reserva (estouro
       máximo de um `max_ads`, como antes).
    """
    limites = market_budgets(session)
    resta = {g: limites[g] - u for g, u in market_usage_today(session, now).items()}
    vez = _keyword_runs_today(session, now)
    fila = _queued_keywords(session)
    for pais, max_ads in fila:
        resta[group_of(pais)] -= max_ads
        vez[pais] = vez.get(pais, 0) + 1
    saldo = _global_left(session, now, fila)

    alvos = (
        session.execute(
            select(Keyword)
            .where(
                Keyword.active.is_(True),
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

    n = 0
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

    # 2) reserva para os países que só vencem mais tarde hoje
    reserva = _floor_reserve(session, now, vez, limites)

    # 3) fatias dos grupos, em rodízio por país
    while por_pais:
        pais = min(por_pais, key=lambda c: (vez.get(c, 0), ordem[por_pais[c][0].id]))
        if resta[group_of(pais)] <= 0 or saldo - reserva <= 0:
            # fatia do grupo (ou orçamento global) gasta: as palavras esperam, sem perder a vez
            # (continuam vencidas e voltam no próximo tick ou no dia seguinte)
            del por_pais[pais]
            continue
        if _enfileira(_tira(pais), pais, PRIORITY_KEYWORD):
            n += 1
    return n, reserva


def _enqueue_pages(session: Session, now: datetime, *, manual: bool = False) -> int:
    alvos = (
        session.execute(
            select(Page)
            .where(
                Page.tracking != "none",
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


def run_daily_tasks(session: Session, now: datetime | None = None) -> int:
    """Enfileira as tarefas diárias, uma vez por dia civil (fuso do sistema). Devolve quantas.

    Hoje: `rollup_day` de ontem (fecha o dia) e de hoje, `revalidate_landings` (fila `enrich`),
    `cleanup_media` (fila `media`) e `cleanup_ops` (fila `ops`), todas com dedupe por dia. O dia
    só é marcado como feito em `daily_tasks_last_run` depois de enfileirar, e um PC desligado por
    vários dias gera uma rodada só (recuperação de atraso, RF-109). Não faz commit.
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
    job = queue.enqueue(
        session, QUEUE_OPS, "cleanup_ops", {},
        dedupe_key=f"cleanup_ops:{hoje.isoformat()}", priority=PRIORITY_DAILY,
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

    resultado.keywords, reserva = _enqueue_keywords(session, agora, manual=manual)
    # páginas só enquanto sobra orçamento além do reservado para o piso dos países
    if ads_seen_today(session, agora) + reserva < get_daily_budget(session):
        resultado.pages = _enqueue_pages(session, agora, manual=manual)
    session.flush()
    if resultado.total:
        log.info(
            "Agendador: %s palavra(s)-chave e %s página(s) enfileiradas",
            resultado.keywords, resultado.pages,
        )
    return resultado
