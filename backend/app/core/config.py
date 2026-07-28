"""
Central configuration. Everything that varies between local dev and
deployment (HF Spaces) is read from environment variables here — nothing
is hardcoded in the services themselves.
"""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-120b"

    chroma_db_path: str = "../data/index/chroma"

    retrieval_top_k: int = 8
    rerank_top_k: int = 4
    rerank_score_threshold: float = 0.0

    allowed_origins: str = "http://localhost:5173"

    @property
    def allowed_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.allowed_origins.split(",") if origin.strip()]


settings = Settings()
