"""Coletor falso: lê os arquivos `.jsonl` de `tests/fixtures` (nunca acessa a internet)."""

from __future__ import annotations

import logging
import time
from collections.abc import Mapping
from pathlib import Path

from adspy.collector.base import CollectResult
from adspy.collector.parse import iter_fixture
from adspy.config import settings

log = logging.getLogger(__name__)

# país -> arquivo de busca por palavra-chave
DEFAULT_KEYWORD_FILES: dict[str, str] = {
    "BR": "ads-br-501.jsonl",
    "US": "ads-us-100.jsonl",
    "MX": "ads-mx-107.jsonl",
}
# arquivo devolvido na coleta de página (qualquer page_id, a menos que haja mapeamento)
DEFAULT_PAGE_FILE = "page-varejo-original-42.jsonl"


class FixtureCollector:
    """Implementa `Collector` com arquivos de teste.

    `keyword_files` (país -> arquivo) e `page_files` (page_id -> arquivo) permitem trocar o
    mapeamento em testes; `page_file` é o arquivo usado quando o page_id não está em `page_files`.
    Caminhos relativos valem a partir de `fixture_dir`.
    """

    def __init__(
        self,
        fixture_dir: str | Path | None = None,
        keyword_files: Mapping[str, str] | None = None,
        page_files: Mapping[str, str] | None = None,
        page_file: str = DEFAULT_PAGE_FILE,
    ) -> None:
        self.fixture_dir = Path(fixture_dir or settings.fixture_dir)
        self.keyword_files = dict(DEFAULT_KEYWORD_FILES if keyword_files is None else keyword_files)
        self.page_files = dict(page_files or {})
        self.page_file = page_file

    def _path(self, name: str) -> Path:
        p = Path(name)
        return p if p.is_absolute() else self.fixture_dir / p

    def _read(self, name: str, max_ads: int) -> CollectResult:
        inicio = time.monotonic()
        path = self._path(name)
        if not path.exists():
            return CollectResult(
                ads=[], complete=False, blocked=False,
                error=f"Arquivo de teste não encontrado: {path}",
            )
        ads = list(iter_fixture(path))
        total = len(ads)
        if max_ads is not None and max_ads >= 0:
            ads = ads[:max_ads]
        log.info(
            "FixtureCollector: %s anúncio(s) de %s (arquivo tem %s)", len(ads), path.name, total
        )
        return CollectResult(
            ads=ads,
            complete=True,
            blocked=False,
            duration_s=time.monotonic() - inicio,
            pages_info={"file": path.name, "total_in_file": total},
        )

    def collect_keyword(
        self, term: str, country: str, max_ads: int, *, exact_phrase: bool = False
    ) -> CollectResult:
        # `exact_phrase` só muda a busca real; a fixture lê o mesmo arquivo do país
        arquivo = self.keyword_files.get((country or "").upper())
        if arquivo is None:
            return CollectResult(
                ads=[], complete=False, blocked=False,
                error=f"Não há arquivo de teste para o país '{country}' (termo '{term}').",
            )
        return self._read(arquivo, max_ads)

    def collect_page(self, page_id: str, country: str, max_ads: int = 3000) -> CollectResult:
        return self._read(self.page_files.get(str(page_id), self.page_file), max_ads)
