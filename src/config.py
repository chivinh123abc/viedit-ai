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

    def summary(self) -> dict:
        """Chỉ các trường này được ghi vào nhật ký cấu hình."""
        return {
            "app_mode": self.app_mode,
            "allow_external": self.allow_external,
            "key_configured": bool(self.provider_api_key),
            "max_upload_mb": self.max_upload_mb,
            "max_workers": self.max_workers,
            "max_requests": self.max_requests,
        }

    def require_provider(self, *, source_allows_external: bool, requests_used: int) -> None:
        """Kiểm tra từng lần gọi trước khi B24 tạo yêu cầu gửi tới nhà cung cấp."""
        if self.app_mode != "real":
            raise PermissionError("Chế độ mock không được gửi yêu cầu thật")
        if not self.allow_external or source_allows_external is not True:
            raise PermissionError("Chưa có quyền gửi dữ liệu ra ngoài")
        if not self.provider_api_key or not self.model_id:
            raise ValueError("Cần PROVIDER_API_KEY và MODEL_ID để dịch thật")
        if type(requests_used) is not int or not 0 <= requests_used < self.max_requests:
            raise PermissionError("Đã hết hạn mức yêu cầu hoặc số lần gọi không hợp lệ")


def load_settings(env_file: Path = ROOT / ".env") -> Settings:
    values = {**dotenv_values(env_file, encoding="utf-8-sig", interpolate=False), **os.environ}

    def value(name: str, default: str = "") -> str:
        return (values.get(name) or default).strip()

    def integer(name: str, fallback: str) -> int:
        try:
            return int(value(name, fallback))
        except ValueError:
            raise ValueError(f"{name} phải là số nguyên") from None

    if value("ALLOW_EXTERNAL", "false").lower() not in {"true", "false"}:
        raise ValueError("ALLOW_EXTERNAL phải là true hoặc false")
    mode = value("APP_MODE", "mock").lower()
    if mode not in {"mock", "real"}:
        raise ValueError("APP_MODE phải là mock hoặc real")
    settings = Settings(
        app_mode=mode,
        allow_external=value("ALLOW_EXTERNAL").lower() == "true",
        model_id=value("MODEL_ID"),
        provider_api_key=value("PROVIDER_API_KEY"),
        max_upload_mb=integer("MAX_UPLOAD_MB", "10"),
        max_workers=integer("MAX_WORKERS", "1"),
        max_requests=integer("MAX_REQUESTS", "0"),
        cache_dir=ROOT / value("CACHE_DIR", ".cache"),
    )
    if settings.max_upload_mb < 1 or settings.max_workers < 1 or settings.max_requests < 0:
        raise ValueError("MAX_UPLOAD_MB và MAX_WORKERS phải dương, MAX_REQUESTS phải từ 0 trở lên")
    return settings
