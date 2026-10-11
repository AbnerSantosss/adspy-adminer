"""Configuração do app, lida do .env (e das variáveis de ambiente)."""

from __future__ import annotations

import logging
import sys
from functools import lru_cache
from urllib.parse import quote_plus

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    postgres_password: str = ""
    # Vazio = montar a partir de postgres_password (a expansão é feita aqui, não no dotenv).
    database_url: str = ""
    test_database_url: str = ""

    media_dir: str = "/data/media"
    export_dir: str = "/data/export"
    models_dir: str = "/data/models"
    backup_dir: str = "/data/backups"
    whisper_model: str = "small"
    static_dir: str = "/srv/frontend"
    tz: str = "America/Sao_Paulo"

    collector: str = "fixture"  # fixture | meta_browser
    fixture_dir: str = "/app/tests/fixtures"
    collect_daily_ad_budget: int = 15000
    collect_window: str = "08:00-23:00"
    auto_pages_limit: int = 150

    # IA de texto. O fornecedor, o modelo e as chaves podem ser trocados na tela de Configurações
    # (gravados na tabela `settings`); o que está aqui é só o padrão/alternativa do `.env`.
    llm_provider: str = "deepseek"  # deepseek | muapi
    deepseek_api_key: str = ""
    llm_base_url: str = "https://api.deepseek.com"
    llm_model: str = "deepseek-chat"
    muapi_api_key: str = ""
    muapi_base_url: str = "https://api.muapi.ai/api/v1"
    muapi_model: str = "deepseek-v4-flash"

    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    digest_to: str = ""

    log_level: str = "INFO"

    @property
    def smtp_enabled(self) -> bool:
        """E-mail configurado: servidor e destinatário preenchidos."""
        return bool(self.smtp_host.strip() and self.digest_to.strip())

    @model_validator(mode="after")
    def _resolve_urls(self) -> Settings:
        senha = quote_plus(self.postgres_password)
        base = f"postgresql+psycopg://adspy:{senha}@db:5432/"
        if not self.database_url:
            self.database_url = base + "adspy"
        else:
            # aceita ${POSTGRES_PASSWORD} escrito literalmente no valor
            self.database_url = self.database_url.replace("${POSTGRES_PASSWORD}", senha)
        if not self.test_database_url:
            if self.database_url.endswith("/adspy"):
                self.test_database_url = self.database_url[: -len("adspy")] + "adspy_test"
            else:
                self.test_database_url = base + "adspy_test"
        else:
            self.test_database_url = self.test_database_url.replace("${POSTGRES_PASSWORD}", senha)
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()


def setup_logging() -> None:
    """Log na saída padrão, uma linha por evento: HH:MM:SS nível mensagem."""
    nivel = getattr(logging, settings.log_level.upper(), logging.INFO)
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s", "%H:%M:%S"))
    raiz = logging.getLogger()
    raiz.handlers[:] = [handler]
    raiz.setLevel(nivel)
    # bibliotecas barulhentas
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)
