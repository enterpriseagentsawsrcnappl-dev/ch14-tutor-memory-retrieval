"""Runtime settings, read from environment variables (12-factor)."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="TUTOR_", extra="ignore")

    database_url: str | None = None          # None: in-memory store (tests, local demo)
    model_provider: str = "offline"          # "offline" or "bedrock" (answer model)
    bedrock_model_id: str = "anthropic.claude-3-5-haiku-20241022-v1:0"
    aws_region: str = "us-east-1"
    retrieval_k: int = 5                     # passages retrieved for each question
    deletion_deadline_hours: int = 24        # PRD FR3: notes are forgotten within 24 hours of a request


@lru_cache
def get_settings() -> Settings:
    return Settings()
