"""Settings from environment variables or .env. Nothing here is secret."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

REPOSITORY = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="MUSICLENS_", env_file=REPOSITORY / ".env", extra="ignore")

    data_dir: Path = Path.home() / "Library" / "Application Support" / "MusicLens"
    host: str = "127.0.0.1"
    port: int = 8765
    web_port: int = 5273
    max_upload_mb: int = 500
    max_duration_minutes: int = 30
    min_free_disk_mb: int = 500
    device: str = "auto"
    ollama_url: str = "http://127.0.0.1:11434"
    runners_dir: Path = REPOSITORY / "packages" / "model-runners"
    web_dist: Path = REPOSITORY / "apps" / "web" / "dist"
    # MusicLens Connect: extra origins allowed to pair (loopback on any port is always allowed), e.g.
    # MUSICLENS_CONNECT_ORIGINS='["https://synthmate.example"]'. Never "*".
    connect_origins: list[str] = []
    connect_max_snapshot_mb: int = 16
    connect_max_asset_mb: int = 512

    @property
    def database_path(self) -> Path:
        return self.data_dir / "musiclens.sqlite3"

    @property
    def models_dir(self) -> Path:
        return self.data_dir / "models"

    @property
    def projects_dir(self) -> Path:
        return self.data_dir / "projects"

    @property
    def cache_dir(self) -> Path:
        return self.data_dir / "cache"

    @property
    def logs_dir(self) -> Path:
        return self.data_dir / "logs"

    @property
    def allowed_origins(self) -> set[str]:
        ports = {self.port, self.web_port}
        return {f"http://{host}:{port}" for host in ("127.0.0.1", "localhost") for port in ports}

    def create_folders(self) -> None:
        for folder in (self.data_dir, self.models_dir, self.projects_dir, self.cache_dir, self.logs_dir):
            folder.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    return Settings()
