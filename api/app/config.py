"""Settings, read once from the environment."""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://intellidocs:intellidocs@localhost:5432/intellidocs"

    anthropic_api_key: str = ""
    anthropic_model: str = "claude-sonnet-5-5"

    embedding_model: str = "BAAI/bge-small-en-v1.5"
    embedding_dim: int = 384

    chunk_tokens: int = 320
    chunk_overlap: int = 60
    top_k: int = 6
    #: Abstention floor, on raw cosine similarity — never on the fused rank
    #: score, which is a function of rank and so is ~1.0 for the top hit of
    #: every question ever asked, including questions about nothing.
    #: Measured, not guessed: see the table in the README.
    min_similarity: float = 0.42

    ocr_min_chars: int = 120

    @property
    def llm_enabled(self) -> bool:
        return bool(self.anthropic_api_key.strip())


@lru_cache
def get_settings() -> Settings:
    return Settings()
