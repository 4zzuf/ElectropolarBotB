from pathlib import Path

from app.config.settings import settings
from app.notifications.profiles import notification_profiles, search_keywords_for_profiles


def test_notification_profiles_default_to_electropolar_only(monkeypatch):
    monkeypatch.setattr(settings, "telegram_chat_id", "111")
    monkeypatch.setattr(settings, "civil_telegram_chat_id", "")

    profiles = notification_profiles()

    assert [profile.name for profile in profiles] == ["electropolar"]
    assert profiles[0].chat_id == "111"
    assert profiles[0].alert_channel == "Telegram"


def test_notification_profiles_add_civil_when_chat_id_exists(monkeypatch):
    monkeypatch.setattr(settings, "telegram_chat_id", "111")
    monkeypatch.setattr(settings, "search_keywords", ["solar"])
    monkeypatch.setattr(settings, "civil_telegram_chat_id", "222")
    monkeypatch.setattr(settings, "civil_keywords_path", Path("app/config/civil_keywords.yml"))
    monkeypatch.setattr(settings, "civil_search_keywords", ["construccion", "puente"])
    monkeypatch.setattr(settings, "civil_telegram_alert_priorities", ["alta"])
    monkeypatch.setattr(settings, "civil_telegram_summary_priorities", ["media", "baja"])

    profiles = notification_profiles()

    assert [profile.name for profile in profiles] == ["electropolar", "civil"]
    assert profiles[1].chat_id == "222"
    assert profiles[1].search_keywords == ["construccion", "puente"]
    assert profiles[1].alert_channel == "Telegram:civil"


def test_search_keywords_for_profiles_merges_active_profiles(monkeypatch):
    monkeypatch.setattr(settings, "telegram_chat_id", "111")
    monkeypatch.setattr(settings, "search_keywords", ["solar", "puente"])
    monkeypatch.setattr(settings, "civil_telegram_chat_id", "222")
    monkeypatch.setattr(settings, "civil_search_keywords", ["puente", "carretera"])

    assert search_keywords_for_profiles() == ["solar", "puente", "carretera"]
    assert search_keywords_for_profiles(["manual"]) == ["manual"]
