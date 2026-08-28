from functools import lru_cache
from pathlib import Path

from pydantic import AnyHttpUrl, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "StatiFy API"
    environment: str = "development"
    api_prefix: str = "/api"
    database_url: str = Field(..., description="Supabase PostgreSQL SQLAlchemy URL")
    supabase_url: AnyHttpUrl
    supabase_jwks_url: AnyHttpUrl | None = None
    supabase_jwt_issuer: AnyHttpUrl | None = None
    supabase_jwt_audience: str = "authenticated"
    cors_origins: str = "http://localhost:5173"
    reports_dir: str = Field(default="generated_reports", description="Directory (relative to the backend working directory, or absolute) where generated PDF reports are written.")

    @property
    def resolved_jwks_url(self) -> str:
        return str(self.supabase_jwks_url or f"{str(self.supabase_url).rstrip('/')}/auth/v1/.well-known/jwks.json")

    @property
    def resolved_issuer(self) -> str:
        return str(self.supabase_jwt_issuer or f"{str(self.supabase_url).rstrip('/')}/auth/v1")

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def reports_directory(self) -> Path:
        return Path(self.reports_dir)


@lru_cache
def get_settings() -> Settings:
    return Settings()

