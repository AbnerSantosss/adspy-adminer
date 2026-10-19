"""Todos os modelos. Importar este pacote registra as tabelas em Base.metadata."""

from adspy.models.base import Base
from adspy.models.creatives import (
    Ad,
    Creative,
    CreativeSnapshot,
    LandingPage,
    MediaAsset,
    PageDailyStat,
    Product,
    ProductDailyStat,
)
from adspy.models.modeling import (
    Collection,
    CollectionItem,
    CreativeAnalysis,
    ModelingBrief,
    MyProduct,
    PipelineCard,
)
from adspy.models.opportunity import AiResult, CampaignResult
from adspy.models.pages import CollectRun, Competitor, Keyword, Page
from adspy.models.system import DomainRule, Job, SavedFilter, Setting, TechSignature

__all__ = [
    "Ad",
    "AiResult",
    "Base",
    "CampaignResult",
    "Collection",
    "CollectionItem",
    "CollectRun",
    "Competitor",
    "Creative",
    "CreativeAnalysis",
    "CreativeSnapshot",
    "DomainRule",
    "Job",
    "Keyword",
    "LandingPage",
    "MediaAsset",
    "ModelingBrief",
    "MyProduct",
    "Page",
    "PageDailyStat",
    "PipelineCard",
    "Product",
    "ProductDailyStat",
    "SavedFilter",
    "Setting",
    "TechSignature",
]
