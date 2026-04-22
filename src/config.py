"""Central configuration loading.

Environment variables are parsed via pydantic-settings. Naming schemas are
loaded from a YAML file. A single Config singleton exposes both.
"""
from __future__ import annotations

import logging
from functools import lru_cache
from pathlib import Path

import yaml
from pydantic import BaseModel
from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger(__name__)


class NamingSchema(BaseModel):
    """One configurable naming template."""

    name: str
    template: str
    description: str = ""


class Settings(BaseSettings):
    """Environment-driven settings."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    ollama_host: str = "http://host.docker.internal:11434"
    ollama_model: str = "qwen2.5:32b-instruct"
    ollama_timeout_seconds: int = 180

    ocr_enabled: bool = True
    ocr_min_text_length: int = 200
    max_pages_for_classification: int = 3

    gradio_server_name: str = "0.0.0.0"
    gradio_server_port: int = 7860

    batch_input_dir: Path = Path("/app/inbox")
    batch_output_dir: Path = Path("/app/outbox")

    schemas_config_path: Path = Path("/app/config/schemas.yaml")

    llm_max_input_chars: int = 8000

    log_level: str = "INFO"


def load_schemas(path: Path) -> list[NamingSchema]:
    """Load naming schemas from YAML. Fails loudly if the file is malformed."""
    if not path.exists():
        logger.warning("Schemas file not found at %s, using defaults", path)
        return _default_schemas()

    with path.open("r", encoding="utf-8") as fh:
        raw = yaml.safe_load(fh)

    if not isinstance(raw, dict) or "schemas" not in raw:
        raise ValueError(f"Invalid schemas file {path}: missing 'schemas' key")

    return [NamingSchema(**item) for item in raw["schemas"]]


def _default_schemas() -> list[NamingSchema]:
    """Fallback if no YAML is available."""
    return [
        NamingSchema(
            name="Hersteller-Basis",
            template="{hersteller}_{geraetetyp}_{modell}_{doktyp}",
            description="Default",
        ),
    ]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


@lru_cache(maxsize=1)
def get_schemas() -> list[NamingSchema]:
    return load_schemas(get_settings().schemas_config_path)
