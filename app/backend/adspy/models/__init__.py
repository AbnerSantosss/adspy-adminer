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
from adspy.models.digital import CreativeDigital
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
from adspy.models.sensitive import (
    ConceptMarket,
    CreativeSensitive,
    LexiconSuggestion,
    LexiconTerm,
)
from adspy.models.store import StoreCatalogItem, StoreSnapshot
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
    "ConceptMarket",
    "Creative",
    "CreativeAnalysis",
    "CreativeDigital",
    "CreativeSensitive",
    "CreativeSnapshot",
    "DomainRule",
    "Job",
    "Keyword",
    "LandingPage",
    "LexiconSuggestion",
    "LexiconTerm",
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
    "StoreCatalogItem",
    "StoreSnapshot",
    "TechSignature",
]
