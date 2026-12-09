"""Application configuration loaded from the project .env file."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    backend_host: str = "0.0.0.0"
    backend_port: int = 8000
    database_path: str = str(PROJECT_ROOT / "data" / "netmon.db")

    # Shared secret the ESP32 uses against /api/esp32/sample
    esp32_api_token: str = ""

    # Telegram
    telegram_bot_token: str = ""
    telegram_allowed_user_ids: str = ""  # comma separated
    telegram_alert_notifications: bool = True

    # Router integration (UPnP IGD control URL, e.g. http://192.168.1.7:1900)
    router_upnp_url: str = ""
    router_name: str = "Router"

    # Optional host interface monitoring (exact counters from /proc/net/dev)
    host_interface: str = ""  # empty = auto-detect default-route interface
    host_monitor_enabled: bool = True

    # ESP32 polling fallback (backend can pull from the device API directly)
    esp32_poll_url: str = ""  # e.g. http://192.168.1.50

    sample_retention_days: int = 7
    bucket_seconds: int = 300

    @property
    def allowed_user_ids(self) -> set[int]:
        out: set[int] = set()
        for part in self.telegram_allowed_user_ids.split(","):
            part = part.strip()
            if part:
                try:
                    out.add(int(part))
                except ValueError:
                    pass
        return out


@lru_cache
def get_settings() -> Settings:
    return Settings()
