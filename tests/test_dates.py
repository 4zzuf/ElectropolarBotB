from datetime import date

from app.utils.dates import parse_date


def test_parse_date_accepts_seace_datetime_with_seconds():
    assert parse_date("26/08/2026 23:59:00") == date(2026, 8, 26)


def test_parse_date_accepts_seace_datetime_without_seconds():
    assert parse_date("22/05/2026 10:00") == date(2026, 5, 22)


def test_parse_date_accepts_iso_datetime():
    assert parse_date("2026-08-20T15:30:00") == date(2026, 8, 20)
