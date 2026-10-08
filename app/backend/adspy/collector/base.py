"""Interface do coletor (plano-backend §6.1) e escolha da implementação por `COLLECTOR`.

O coletor só devolve o JSON bruto dos anúncios; leitura e gravação ficam em
`collector/parse.py` e `ingest/upsert.py`. Assim o coletor é trocável (RNF-09):
`fixture` lê arquivos de teste e `meta_browser` navega na Biblioteca de Anúncios.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol, runtime_checkable

from adspy.config import settings


class CollectorUnavailable(RuntimeError):
    """O coletor configurado não existe ou não pôde ser carregado (mensagem em português)."""


@dataclass
class CollectResult:
    """Resultado de uma execução de coleta."""

    ads: list[dict] = field(default_factory=list)  # JSON bruto de cada anúncio, como a Meta devolve
    complete: bool = False  # a lista chegou ao fim?
    blocked: bool = False  # houve sinal de bloqueio?
    error: str | None = None  # mensagem para o usuário (português), se algo deu errado
    http_errors: list[int] = field(default_factory=list)
    duration_s: float = 0.0
    # metadados opcionais (ex.: {"has_next_page": False, "scrolls": 12}); nunca obrigatórios
    pages_info: dict[str, Any] | None = None


@runtime_checkable
class Collector(Protocol):
    def collect_keyword(self, term: str, country: str, max_ads: int) -> CollectResult: ...

    def collect_page(self, page_id: str, country: str, max_ads: int = 3000) -> CollectResult: ...


def get_collector(name: str | None = None) -> Collector:
    """Devolve o coletor escolhido em `settings.collector` (ou o nome informado).

    `meta_browser` é importado só aqui, para que o resto do app e os testes não dependam
    do Playwright.
    """
    nome = (name or settings.collector or "").strip().lower()
    if nome == "fixture":
        from adspy.collector.fixture import FixtureCollector

        return FixtureCollector()
    if nome == "meta_browser":
        try:
            from adspy.collector.meta_browser import MetaBrowserCollector
        except ImportError as exc:
            raise CollectorUnavailable(
                "O coletor real (meta_browser) não está disponível neste ambiente "
                f"({exc}). Use COLLECTOR=fixture ou rode o worker de coleta com o navegador "
                "instalado."
            ) from exc
        return MetaBrowserCollector()
    raise CollectorUnavailable(
        f"Coletor desconhecido: '{nome}'. Valores aceitos em COLLECTOR: fixture, meta_browser."
    )
