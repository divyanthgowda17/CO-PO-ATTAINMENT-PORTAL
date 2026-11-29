"""Application settings loaded from environment variables (see backend/.env.example)."""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "CO-PO Attainment Portal API"
    environment: str = "development"

    # PostgreSQL in Docker/production. SQLite is accepted for local tests only.
    database_url: str = "postgresql+psycopg://copo:copo@localhost:5432/copo"

    # JWT. The default is for local development only; production must override it.
    secret_key: str = "dev-only-change-me"
    access_token_expire_minutes: int = 480
    jwt_algorithm: str = "HS256"

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Upload limits
    max_upload_mb: int = 10

    # Header line of the generated workbook (sheet "1. Course Details", cell A1).
    institution_name: str = "RV College of Engineering®"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
