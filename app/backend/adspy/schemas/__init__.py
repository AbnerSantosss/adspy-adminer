"""Schemas Pydantic da API (resposta e corpo das requisições)."""

from adspy.schemas.creatives import (
    AdOut,
    CreativeCard,
    CreativeDetail,
    CreativeFull,
    CreativeList,
    CreativePatch,
    LandingPageOut,
    MediaOut,
    PageFull,
    PageRef,
    ProductFull,
    ProductRef,
    SnapshotOut,
)
from adspy.schemas.health import HealthOut
from adspy.schemas.keywords import (
    JobQueued,
    KeywordCreate,
    KeywordList,
    KeywordOut,
    KeywordPatch,
)
from adspy.schemas.meta import MetaOptions, SortOption
from adspy.schemas.runs import RunList, RunOut

__all__ = [
    "AdOut",
    "CreativeCard",
    "CreativeDetail",
    "CreativeFull",
    "CreativeList",
    "CreativePatch",
    "HealthOut",
    "JobQueued",
    "KeywordCreate",
    "KeywordList",
    "KeywordOut",
    "KeywordPatch",
    "LandingPageOut",
    "MediaOut",
    "MetaOptions",
    "PageFull",
    "PageRef",
    "ProductFull",
    "ProductRef",
    "RunList",
    "RunOut",
    "SnapshotOut",
    "SortOption",
]
