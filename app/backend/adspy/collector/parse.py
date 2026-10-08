"""Leitura do JSON bruto da Biblioteca de Anúncios da Meta (plano-backend §7.1 e §7.2).

Funções puras: não acessam banco nem rede.
"""

from __future__ import annotations

import json
from collections import defaultdict
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone, tzinfo
from pathlib import Path
from typing import Any

try:  # depende do sistema ter o banco de fusos horários
    from zoneinfo import ZoneInfo

    TZ: tzinfo = ZoneInfo("America/Sao_Paulo")
except Exception:  # sem tzdata (ex.: Windows puro); o Brasil não tem horário de verão desde 2019
    TZ = timezone(timedelta(hours=-3))


@dataclass
class AdRecord:
    ad_archive_id: str
    collation_id: str | None
    collation_count: int | None
    creative_key: str
    page_id: str
    page_name: str
    page_profile_uri: str | None
    page_like_count: int | None
    page_profile_picture_url: str | None
    page_categories: list[str]
    is_active: bool
    start_date: date | None
    end_date: date | None
    publisher_platform: list[str]
    display_format: str
    body_text: str | None
    title: str | None
    link_description: str | None
    caption: str | None
    cta_text: str | None
    cta_type: str | None
    link_url: str | None
    thumb_url: str | None
    video_hd_url: str | None
    video_sd_url: str | None
    image_urls: list[str]
    card_count: int
    raw: dict = field(repr=False)
    # dados de alcance que a Meta publica só em parte dos anúncios (None = "sem dado")
    impressions_text: str | None = None
    impressions_index: int | None = None
    total_active_time_s: int | None = None
    reach_estimate_text: str | None = None
    target_countries: list[str] | None = None
    eu_reach: dict | None = None


# --------------------------------------------------------------------------- auxiliares


def _s(value: Any) -> str | None:
    """Texto não vazio ou None."""
    if value is None:
        return None
    if not isinstance(value, str):
        value = str(value)
    return value if value.strip() else None


def _first(*values: Any) -> str | None:
    for v in values:
        s = _s(v)
        if s:
            return s
    return None


def _int(value: Any) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _list_of_dicts(value: Any) -> list[dict]:
    if not isinstance(value, list):
        return []
    return [x for x in value if isinstance(x, dict)]


def _ts_to_date(value: Any) -> date | None:
    n = _int(value)
    if n is None or n <= 0:
        return None
    try:
        return datetime.fromtimestamp(n, tz=TZ).date()
    except (OverflowError, OSError, ValueError):
        return None


def _body_text(body: Any) -> str | None:
    """`body` pode vir como dict {"text": ...}, como texto puro ou ausente."""
    if isinstance(body, dict):
        return _s(body.get("text"))
    return _s(body)


def _image_url(img: dict) -> str | None:
    return _first(img.get("original_image_url"), img.get("resized_image_url"))


def _impressions(raw: dict) -> tuple[str | None, int | None]:
    """Faixa de impressões (`impressions_with_index`). Índice -1 ou ausente = sem dado."""
    bloco = raw.get("impressions_with_index")
    if not isinstance(bloco, dict):
        return None, None
    indice = _int(bloco.get("impressions_index"))
    if indice is None or indice < 0:
        return None, None
    return _s(bloco.get("impressions_text")), indice


def _range_text(value: Any) -> str | None:
    """Faixa como texto: aceita texto pronto, número ou {"lower_bound": a, "upper_bound": b}."""
    if isinstance(value, dict):
        lo, hi = _int(value.get("lower_bound")), _int(value.get("upper_bound"))
        if lo is not None and hi is not None:
            return f"{lo} a {hi}"
        if lo is not None:
            return f"{lo} ou mais"
        return str(hi) if hi is not None else None
    if isinstance(value, bool):
        return None
    if isinstance(value, int | float):
        return str(int(value))
    return _s(value)


def _country_codes(value: Any) -> list[str] | None:
    """Lista de países de entrega (`targeted_or_reached_countries`), sem repetição."""
    if not isinstance(value, list):
        return None
    codigos: list[str] = []
    for item in value:
        if isinstance(item, dict):
            item = item.get("country") or item.get("code") or item.get("name")
        if isinstance(item, str) and len(item.strip()) == 2 and item.strip().isalpha():
            codigo = item.strip().upper()
            if codigo not in codigos:
                codigos.append(codigo)
    return codigos or None


def _eu_reach(raw: dict) -> dict | None:
    """Alcance na União Europeia: total e por país, quando a Meta publica (regra da DSA)."""
    total = _int(raw.get("eu_total_reach"))
    por_pais: dict[str, int] = {}
    por_idade: dict[str, dict[str, int]] = {}
    for bloco in _list_of_dicts(raw.get("age_country_gender_reach_breakdown")):
        pais = _s(bloco.get("country"))
        if not pais:
            continue
        soma = 0
        for faixa in _list_of_dicts(bloco.get("age_gender_breakdowns")):
            idade = _s(faixa.get("age_range"))
            for chave in ("male", "female", "unknown"):
                valor = _int(faixa.get(chave)) or 0
                soma += valor
                if idade and valor > 0:
                    linha = por_idade.setdefault(idade, {"male": 0, "female": 0, "unknown": 0})
                    linha[chave] += valor
        if soma > 0:
            por_pais[pais.upper()] = por_pais.get(pais.upper(), 0) + soma
    if (total is None or total <= 0) and not por_pais:
        return None
    return {
        "total": total if total and total > 0 else None,
        "by_country": por_pais,
        "by_age_gender": por_idade,
    }


# --------------------------------------------------------------------------- parse


def parse_ad(raw: dict) -> AdRecord:
    """Converte um anúncio bruto em `AdRecord`. Tolerante a campos ausentes ou None."""
    raw = raw or {}
    snap = raw.get("snapshot")
    if not isinstance(snap, dict):
        snap = {}
    cards = _list_of_dicts(snap.get("cards"))
    videos = _list_of_dicts(snap.get("videos"))
    images = _list_of_dicts(snap.get("images"))

    ad_archive_id = str(raw.get("ad_archive_id") or "")
    collation_id = _s(raw.get("collation_id"))
    creative_key = collation_id or f"solo:{ad_archive_id}"

    body_text = _body_text(snap.get("body"))
    if not body_text:
        body_text = next((t for t in (_body_text(c.get("body")) for c in cards) if t), None)

    link_url = _s(snap.get("link_url")) or next(
        (u for u in (_s(c.get("link_url")) for c in cards) if u), None
    )

    image_urls = [u for u in (_image_url(i) for i in images) if u]
    card_image_urls = [u for u in (_image_url(c) for c in cards) if u]

    # miniatura: preview do vídeo, senão primeira imagem, senão imagem do primeiro card
    thumb_url = (
        next((u for u in (_s(v.get("video_preview_image_url")) for v in videos) if u), None)
        or (image_urls[0] if image_urls else None)
        or (card_image_urls[0] if card_image_urls else None)
        or next((u for u in (_s(c.get("video_preview_image_url")) for c in cards) if u), None)
    )

    # vídeo: primeiro vídeo do snapshot, senão primeiro card com vídeo
    video_hd_url = video_sd_url = None
    for v in videos + cards:
        hd, sd = _s(v.get("video_hd_url")), _s(v.get("video_sd_url"))
        if hd or sd:
            video_hd_url, video_sd_url = hd, sd
            break

    cats = snap.get("page_categories")
    page_categories = [str(c) for c in cats if c] if isinstance(cats, list) else []
    plat = raw.get("publisher_platform")
    publisher_platform = [str(p) for p in plat if p] if isinstance(plat, list) else []
    impressions_text, impressions_index = _impressions(raw)
    tempo_ativo = _int(raw.get("total_active_time"))

    return AdRecord(
        ad_archive_id=ad_archive_id,
        collation_id=collation_id,
        collation_count=_int(raw.get("collation_count")),
        creative_key=creative_key,
        page_id=str(raw.get("page_id") or snap.get("page_id") or ""),
        page_name=_first(raw.get("page_name"), snap.get("page_name")) or "",
        page_profile_uri=_s(snap.get("page_profile_uri")),
        page_like_count=_int(snap.get("page_like_count")),
        page_profile_picture_url=_s(snap.get("page_profile_picture_url")),
        page_categories=page_categories,
        is_active=bool(raw.get("is_active")),
        start_date=_ts_to_date(raw.get("start_date")),
        end_date=_ts_to_date(raw.get("end_date")),
        publisher_platform=publisher_platform,
        display_format=_s(snap.get("display_format")) or "UNKNOWN",
        body_text=body_text,
        title=_s(snap.get("title")),
        link_description=_s(snap.get("link_description")),
        caption=_s(snap.get("caption")),
        cta_text=_s(snap.get("cta_text")),
        cta_type=_s(snap.get("cta_type")),
        link_url=link_url,
        thumb_url=thumb_url,
        video_hd_url=video_hd_url,
        video_sd_url=video_sd_url,
        image_urls=image_urls,
        card_count=len(cards),
        raw=raw,
        impressions_text=impressions_text,
        impressions_index=impressions_index,
        total_active_time_s=tempo_ativo if tempo_ativo and tempo_ativo > 0 else None,
        reach_estimate_text=_range_text(raw.get("reach_estimate")),
        target_countries=_country_codes(raw.get("targeted_or_reached_countries")),
        eu_reach=_eu_reach(raw),
    )


def parse_many(raws: Iterable[dict]) -> list[AdRecord]:
    return [parse_ad(r) for r in raws]


def iter_fixture(path: str | Path) -> Iterator[dict]:
    """Lê um `.jsonl` e devolve o anúncio de cada linha.

    Aceita linhas `{"origem": ..., "ad": {...}}` ou o anúncio direto.
    """
    with Path(path).open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            obj = json.loads(line)
            if isinstance(obj, dict) and isinstance(obj.get("ad"), dict):
                yield obj["ad"]
            elif isinstance(obj, dict):
                yield obj


def group_active_ads(records: Iterable[AdRecord]) -> dict[str, int]:
    """`active_ads` por `creative_key`.

    Maior `collation_count` do grupo; se todos vierem vazios, o número de
    `ad_archive_id` distintos vistos com a chave (mínimo 1).
    """
    counts: dict[str, list[int]] = defaultdict(list)
    ids: dict[str, set[str]] = defaultdict(set)
    for r in records:
        ids[r.creative_key].add(r.ad_archive_id)
        if r.collation_count:
            counts[r.creative_key].append(r.collation_count)
    return {key: (max(counts[key]) if counts[key] else max(1, len(ids[key]))) for key in ids}
