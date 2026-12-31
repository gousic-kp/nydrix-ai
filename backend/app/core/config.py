"""Application configuration loaded from environment variables."""

from functools import lru_cache
import os
from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parents[2]
DEFAULT_DB_PATH = (
    "/tmp/nydrix.db"
    if os.environ.get("VERCEL")
    else (BASE_DIR / "nydrix.db").as_posix()
)


class Settings(BaseSettings):
    app_name: str = "NYDRIX AI"
    app_tagline: str = "Intelligence That Understands the Driver."
    nydrix_env: str = "development"
    database_url: str = f"sqlite:///{DEFAULT_DB_PATH}"

    jwt_secret_key: str = "nydrix-dev-secret-change-in-production-9f8e7d6c5b4a"
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 1440

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,https://nydrix-ai.vercel.app"

    openweather_api_key: str = ""
    traffic_api_key: str = ""
    maps_api_key: str = ""
    google_maps_api_key: str = ""
    openai_api_key: str = ""

    # Optional Authorized Emergency SMS (Twilio) & Email (SMTP) Providers
    twilio_account_sid: str = ""
    twilio_auth_token: str = ""
    twilio_from_number: str = ""
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from_email: str = ""

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR.parent / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def effective_google_maps_key(self) -> str:
        return (self.google_maps_api_key or self.maps_api_key).strip()

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def external_integrations(self) -> dict:
        return {
            "weather_api_configured": bool(self.openweather_api_key.strip()),
            "traffic_api_configured": bool(self.traffic_api_key.strip()),
            "maps_api_configured": bool(self.effective_google_maps_key),
            "sms_provider_configured": bool(
                self.twilio_account_sid.strip()
                and self.twilio_auth_token.strip()
                and self.twilio_from_number.strip()
            ),
            "email_provider_configured": bool(
                self.smtp_host.strip() and self.smtp_user.strip() and self.smtp_password.strip()
            ),
            "llm_api_configured": bool(self.openai_api_key.strip()),
        }


@lru_cache()
def get_settings() -> Settings:
    return Settings()
