import pytest

from app.notifications.message_templates import daily_summary, opportunity_alert
from app.notifications.telegram_bot import TelegramNotifier, build_action_keyboard


def test_build_action_keyboard_is_empty_without_seace_url():
    assert build_action_keyboard() is None


def test_build_action_keyboard_includes_seace_url():
    keyboard = build_action_keyboard("https://example.com")

    assert keyboard is not None
    assert keyboard.inline_keyboard[0][0].url == "https://example.com"


def test_build_action_keyboard_prioritizes_requirement_and_quote_urls():
    keyboard = build_action_keyboard(
        seace_url="https://example.com/ficha",
        requirement_url="https://example.com/requerimiento.pdf",
        quote_url="https://example.com/cotizar",
    )

    assert keyboard is not None
    assert [button.url for row in keyboard.inline_keyboard for button in row] == [
        "https://example.com/requerimiento.pdf",
        "https://example.com/cotizar",
    ]


def test_daily_summary_is_compact_and_links_each_item():
    message = daily_summary(
        [
            {
                "priority": "media",
                "score": 55,
                "deadline": "2026-08-30",
                "seace_code": "CM-1",
                "title": "ADQUISICION DE KIT DE SISTEMA SOLAR DE IRRIGACION PARA PASTOS BAJO RIEGO CON TITULO MUY LARGO",
                "entity_name": "GOBIERNO REGIONAL DE UCAYALI SEDE CENTRAL",
                "requirement_url": "https://prod6.seace.gob.pe/requerimiento.pdf",
                "seace_url": "https://prod6.seace.gob.pe/ficha",
            }
        ]
    )

    assert '<a href="https://prod6.seace.gob.pe/requerimiento.pdf">' in message
    assert "…" in message
    assert "55/100" in message
    assert "vence 2026-08-30" in message


def test_daily_summary_deduplicates_exact_items():
    item = {
        "priority": "baja",
        "score": 20,
        "seace_code": "CM-2",
        "title": "Panel solar",
        "entity_name": "Municipalidad",
        "seace_url": "https://example.com/ficha",
    }

    message = daily_summary([item, item.copy()])

    assert "Resumen diario SolarBot SEACE</b> (1)" in message
    assert message.count("Panel solar") == 1


def test_opportunity_alert_uses_civil_profile_copy():
    message = opportunity_alert(
        {
            "profile_name": "civil",
            "source": "seace",
            "entity_name": "Municipalidad",
            "seace_code": "AS-001",
            "region": "CUSCO",
            "object_type": "Servicio",
            "title": "Construccion de puente vehicular",
            "priority": "alta",
            "score": 70,
        }
    )

    assert "Nueva oportunidad civil en SEACE" in message
    assert "Nueva oportunidad solar" not in message
    assert "Revisar alcance, ubicacion y metrados" in message


def test_telegram_notifier_requires_token():
    notifier = TelegramNotifier(token=" ", chat_id="123")

    with pytest.raises(RuntimeError, match="TELEGRAM_BOT_TOKEN"):
        notifier._application(require_chat=True)


def test_telegram_notifier_requires_chat_for_sending():
    notifier = TelegramNotifier(token="token", chat_id="")

    with pytest.raises(RuntimeError, match="TELEGRAM_CHAT_ID"):
        notifier._application(require_chat=True)
