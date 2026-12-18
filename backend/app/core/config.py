from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
DEV_SECRET_KEY = "dev-only-insecure-secret-key-change-me-0123456789"


class Settings(BaseSettings):
    """Application settings loaded from environment variables or a .env file."""

    model_config = SettingsConfigDict(
        env_file=(BACKEND_DIR.parent / ".env", BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "LexFlow AI"
    environment: Literal["development", "test", "production"] = "development"

    database_url: str = f"sqlite:///{(BACKEND_DIR / 'lexflow.db').as_posix()}"

    secret_key: str = DEV_SECRET_KEY
    access_token_expire_minutes: int = 480

    storage_dir: Path = BACKEND_DIR / "storage"
    max_upload_mb: int = Field(default=20, ge=1, le=200)
    max_files_per_upload: int = Field(default=10, ge=1, le=50)
    max_pdf_pages: int = Field(default=500, ge=1)

    cors_origins: Annotated[list[str], NoDecode] = ["http://localhost:5173"]

    processing_mode: Literal["background", "inline"] = "background"
    processing_workers: int = Field(default=2, ge=1, le=8)
    max_processing_attempts: int = Field(default=3, ge=1, le=10)

    classification_threshold: float = Field(default=0.6, ge=0.0, le=1.0)
    min_classification_chars: int = Field(default=80, ge=0)

    admin_email: str | None = None
    admin_password: str | None = None
    admin_name: str = "Administrador"

    @field_validator("cors_origins", mode="before")
    @classmethod
    def split_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value

    @model_validator(mode="after")
    def check_production_secrets(self) -> "Settings":
        if self.environment == "production" and (
            self.secret_key == DEV_SECRET_KEY or len(self.secret_key) < 32
        ):
            raise ValueError("SECRET_KEY must be set to a random value of 32+ chars in production")
        return self

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    return Settings()
