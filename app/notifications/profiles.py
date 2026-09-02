from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from app.config.settings import settings


@dataclass(frozen=True)
class NotificationProfile:
    name: str
    chat_id: str
    keywords_path: Path
    search_keywords: list[str]
    alert_priorities: set[str]
    summary_priorities: set[str]
    alert_channel: str


def notification_profiles() -> list[NotificationProfile]:
    profiles = [
        NotificationProfile(
            name="electropolar",
            chat_id=settings.telegram_chat_id,
            keywords_path=settings.keywords_path,
            search_keywords=settings.search_keywords,
            alert_priorities=set(settings.telegram_alert_priorities),
            summary_priorities=set(settings.telegram_summary_priorities),
            alert_channel="Telegram",
        )
    ]
    if settings.civil_telegram_chat_id:
        profiles.append(
            NotificationProfile(
                name="civil",
                chat_id=settings.civil_telegram_chat_id,
                keywords_path=settings.civil_keywords_path,
                search_keywords=settings.civil_search_keywords,
                alert_priorities=set(settings.civil_telegram_alert_priorities),
                summary_priorities=set(settings.civil_telegram_summary_priorities),
                alert_channel="Telegram:civil",
            )
        )
    return profiles


def search_keywords_for_profiles(search_keywords: list[str] | None = None) -> list[str] | None:
    if search_keywords is not None:
        return search_keywords
    keywords: list[str] = []
    seen: set[str] = set()
    for profile in notification_profiles():
        for keyword in profile.search_keywords:
            clean = keyword.strip()
            key = clean.lower()
            if clean and key not in seen:
                seen.add(key)
                keywords.append(clean)
    return keywords
