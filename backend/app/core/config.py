"""Application settings, read from environment variables or a local .env file."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_DIR = BACKEND_DIR.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(PROJECT_DIR / ".env", BACKEND_DIR / ".env"),
        env_ignore_empty=True,
        extra="ignore",
    )

    environment: Literal["development", "test", "production"] = "development"

    # PostgreSQL remains the default for production. Demo mode supplies SQLite itself.
    database_url: str | None = None
    demo_mode: bool = False
    cors_origins: str = "http://localhost:5173"
    # Host names FixIt answers to. Without a sign-in, this keeps other websites from reading
    # the data by pointing their own name at this computer (DNS rebinding).
    allowed_hosts: str = "localhost,127.0.0.1"

    storage_dir: Path = BACKEND_DIR / "storage"
    max_image_mb: int = Field(default=8, ge=1, le=25)
    max_images_per_device: int = Field(default=40, ge=1)

    # Photo analysis. "auto" uses the local CLIP model if its files are present.
    vision_provider: Literal["auto", "clip", "none"] = "auto"
    clip_model_dir: Path = PROJECT_DIR / "ml" / "models" / "clip-vit-base-patch16"
    clip_threshold: float = Field(default=0.85, gt=0.5, lt=1)

    # Optional online help to recognise a problem from its description. Off without a key.
    gemini_api_key: SecretStr | None = None
    gemini_model: str = Field(default="gemini-3.5-flash-lite", pattern=r"^[\w.-]+$")

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def allowed_host_list(self) -> list[str]:
        return [host.strip() for host in self.allowed_hosts.split(",") if host.strip()]

    @property
    def max_image_bytes(self) -> int:
        return self.max_image_mb * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    return Settings()
