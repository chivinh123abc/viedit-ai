"""Cấu hình dùng chung của ViEdit AI."""

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class Settings:
    app_mode: str
    allow_external: bool
    model_id: str
    provider_api_key: str = field(repr=False)
    max_upload_mb: int
    max_workers: int
    max_requests: int
    cache_dir: Path


def load_settings(env_file: Path = ROOT / ".env") -> Settings:
    values = {**dotenv_values(env_file, encoding="utf-8-sig"), **os.environ}

    def value(name: str, default: str = "") -> str:
        return (values.get(name) or default).strip()

    mode = value("APP_MODE", "mock").lower()
    if mode not in {"mock", "real"}:
        raise ValueError("APP_MODE phải là mock hoặc real")
    settings = Settings(
        app_mode=mode,
        allow_external=value("ALLOW_EXTERNAL").lower() == "true",
        model_id=value("MODEL_ID"),
        provider_api_key=value("PROVIDER_API_KEY"),
        max_upload_mb=int(value("MAX_UPLOAD_MB", "10")),
        max_workers=int(value("MAX_WORKERS", "1")),
        max_requests=int(value("MAX_REQUESTS", "0")),
        cache_dir=ROOT / value("CACHE_DIR", ".cache"),
    )
    if settings.max_upload_mb < 1 or settings.max_workers < 1 or settings.max_requests < 0:
        raise ValueError("MAX_UPLOAD_MB và MAX_WORKERS phải dương, MAX_REQUESTS phải từ 0 trở lên")
    return settings
