from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    github_token: str
    github_repo: str  # Format: "owner/repo-name"
    github_branch: str = "main"
    github_api_base: str = "https://api.github.com"
    database_url: str = "sqlite+aiosqlite:///./ontology_audit.db"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")


@lru_cache
def get_settings() -> Settings:
    return Settings()
