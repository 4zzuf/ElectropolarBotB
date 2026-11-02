from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
import pytest
import requests

import app.main as main
from app.database.models import Base, Opportunity, ScanRun
from app.seace.scraper import SeaceScraper


@pytest.mark.parametrize("oece_status", [200, 403])
def test_scan_reports_oece_failure_without_losing_seace_results(monkeypatch, oece_status):
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine)
    warnings = []

    def get(url, **kwargs):
        response = requests.Response()
        response.status_code = oece_status
        response.url = url
        response._content = b'{"data":[]}' if oece_status == 200 else b'{"RequestId":"blocked-123"}'
        return response

    monkeypatch.setattr(main, "init_db", lambda: None)
    monkeypatch.setattr(main, "SessionLocal", sessions)
    monkeypatch.setattr(main, "export_opportunities_csv", lambda: "unused.csv")
    monkeypatch.setattr(main, "_send_admin_warning", warnings.append)
    monkeypatch.setattr(main.settings, "telegram_enabled", False)
    monkeypatch.setattr(main.settings, "civil_telegram_chat_id", "")
    monkeypatch.setattr(main.settings, "oece_enabled", True)
    monkeypatch.setattr(main.settings, "seace_source", "openegocio")
    monkeypatch.setattr(main.settings, "seace_request_delay_seconds", 0)
    monkeypatch.setattr("app.seace.scraper.requests.get", get)
    monkeypatch.setattr(SeaceScraper, "_search_openegocio", lambda self, query: [{
        "source": "seace_oportunidades_negocio", "seace_code": "SEACE-123", "title": "Panel solar",
    }])

    try:
        results = main.run_once(["solar"], ["CUSCO", "PUNO"])
        assert len(results) == 1
        with sessions() as session:
            run = session.scalar(select(ScanRun))
            assert run.processed_count == 1
            assert session.scalar(select(Opportunity)).seace_code == "SEACE-123"
            if oece_status == 403:
                assert run.status == "partial"
                assert "blocked-123" in run.error_message
                assert len(warnings) == 1
                assert "corrida parcial" in warnings[0]
            else:
                assert run.status == "success"
                assert run.error_message is None
                assert warnings == []
    finally:
        engine.dispose()
