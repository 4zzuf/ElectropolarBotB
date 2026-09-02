from __future__ import annotations

from dataclasses import dataclass, field
import os
from pathlib import Path

try:
    from dotenv import load_dotenv
except ModuleNotFoundError:
    def load_dotenv() -> None:
        return None

load_dotenv()


def _env(name: str, default: str = "") -> str:
    value = os.getenv(name)
    if value is not None:
        return value
    file_path = os.getenv(f"{name}_FILE")
    if file_path:
        try:
            return Path(file_path).read_text(encoding="utf-8").strip()
        except OSError:
            return default
    return default


def _csv(value: str | None) -> list[str]:
    if not value:
        return []
    return [item.strip() for item in value.split(",") if item.strip()]


def _bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "y", "on"}


@dataclass
class Settings:
    database_url: str = _env("DATABASE_URL", "sqlite:///solarbot.db")
    telegram_bot_token: str = _env("TELEGRAM_BOT_TOKEN")
    telegram_chat_id: str = _env("TELEGRAM_CHAT_ID")
    civil_telegram_chat_id: str = _env("CIVIL_TELEGRAM_CHAT_ID")
    civil_keywords_path: Path = Path(os.getenv("CIVIL_KEYWORDS_PATH", "app/config/civil_keywords.yml"))
    civil_search_keywords: list[str] = field(
        default_factory=lambda: _csv(
            os.getenv(
                "CIVIL_SEARCH_KEYWORDS",
                "obra civil,construccion,carretera,puente,pavimento,vereda,saneamiento,agua potable,alcantarillado,expediente tecnico",
            )
        )
    )
    civil_telegram_alert_priorities: list[str] = field(
        default_factory=lambda: _csv(os.getenv("CIVIL_TELEGRAM_ALERT_PRIORITIES", "alta"))
    )
    civil_telegram_summary_priorities: list[str] = field(
        default_factory=lambda: _csv(os.getenv("CIVIL_TELEGRAM_SUMMARY_PRIORITIES", "media,baja"))
    )
    seace_headless: bool = os.getenv("SEACE_HEADLESS", "true").lower() == "true"
    attendable_regions: list[str] = field(
        default_factory=lambda: _csv(
            os.getenv("ATTENDABLE_REGIONS", "Cusco,Puno,Madre de Dios,Arequipa,Apurimac,Ayacucho,Moquegua,Tacna")
        )
    )
    attractive_amount: float = float(os.getenv("ATTRACTIVE_AMOUNT", "50000"))
    data_dir: Path = Path(os.getenv("DATA_DIR", "data"))
    keywords_path: Path = Path(os.getenv("KEYWORDS_PATH", "app/config/solar_keywords.yml"))
    search_keywords: list[str] = field(
        default_factory=lambda: _csv(os.getenv("SEACE_SEARCH_KEYWORDS", "solar,electricos,materiales electricos,electrico"))
    )
    seace_departments: list[str] = field(
        default_factory=lambda: _csv(
            os.getenv("SEACE_DEPARTMENTS", "CUSCO,PUNO,MADRE DE DIOS,AREQUIPA,APURIMAC,AYACUCHO,MOQUEGUA,TACNA")
        )
    )
    seace_source: str = os.getenv("SEACE_SOURCE", "openegocio")
    seace_openegocio_base_url: str = os.getenv(
        "SEACE_OPENEGOCIO_BASE_URL",
        "https://prod4.seace.gob.pe:8086/api/oportunidades",
    )
    seace_object_codes: list[str] = field(default_factory=lambda: _csv(os.getenv("SEACE_OBJECT_CODES", "62,63,64,65")))
    seace_request_delay_seconds: float = float(os.getenv("SEACE_REQUEST_DELAY_SECONDS", "2"))
    seace_request_timeout_seconds: int = int(os.getenv("SEACE_REQUEST_TIMEOUT_SECONDS", "60"))
    scan_interval_hours: int = int(os.getenv("SCAN_INTERVAL_HOURS", "3"))
    scan_jitter_minutes: int = int(os.getenv("SCAN_JITTER_MINUTES", "20"))
    daily_scan_hour: int = int(os.getenv("DAILY_SCAN_HOUR", "6"))
    daily_scan_minute: int = int(os.getenv("DAILY_SCAN_MINUTE", "0"))
    daily_summary_hour: int = int(os.getenv("DAILY_SUMMARY_HOUR", "18"))
    daily_summary_minute: int = int(os.getenv("DAILY_SUMMARY_MINUTE", "0"))
    seace_max_pages: int = int(os.getenv("SEACE_MAX_PAGES", "0"))
    seace_capture_detail_urls: bool = _bool(os.getenv("SEACE_CAPTURE_DETAIL_URLS"), False)
    results_csv_path: Path = Path(os.getenv("RESULTS_CSV_PATH", "data/processed/opportunities.csv"))
    telegram_alert_priorities: list[str] = field(
        default_factory=lambda: _csv(os.getenv("TELEGRAM_ALERT_PRIORITIES", "alta"))
    )
    telegram_summary_enabled: bool = _bool(os.getenv("TELEGRAM_SUMMARY_ENABLED"), True)
    telegram_summary_priorities: list[str] = field(
        default_factory=lambda: _csv(os.getenv("TELEGRAM_SUMMARY_PRIORITIES", "media,baja"))
    )
    telegram_summary_limit: int = int(os.getenv("TELEGRAM_SUMMARY_LIMIT", "15"))
    telegram_error_alerts: bool = _bool(os.getenv("TELEGRAM_ERROR_ALERTS"), True)
    telegram_enabled: bool = _bool(os.getenv("TELEGRAM_ENABLED"), True)
    oece_enabled: bool = _bool(os.getenv("OECE_ENABLED"), True)
    oece_base_url: str = os.getenv(
        "OECE_BASE_URL",
        "https://prod6.seace.gob.pe/v1/s8uit-services",
    )
    oece_public_base_url: str = os.getenv(
        "OECE_PUBLIC_BASE_URL",
        "https://prod6.seace.gob.pe/buscador-publico/contrataciones",
    )
    oece_page_size: int = int(os.getenv("OECE_PAGE_SIZE", "50"))
    oece_max_pages: int = int(os.getenv("OECE_MAX_PAGES", "0"))
    oece_fetch_details: bool = _bool(os.getenv("OECE_FETCH_DETAILS"), True)
    oece_fetch_files: bool = _bool(os.getenv("OECE_FETCH_FILES"), True)


settings = Settings()
