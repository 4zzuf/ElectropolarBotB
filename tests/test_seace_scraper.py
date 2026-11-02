import json

import pytest
import requests

from app.seace.scraper import SearchQuery, SeaceScraper


def test_normalize_procedimiento_row_maps_seace_columns():
    row = {
        "source": "procedimientos_seleccion",
        "nombre o sigla de la entidad": "Municipalidad Distrital",
        "fecha y hora de publicacion": "22/05/2026 10:00",
        "nomenclatura": "AS-SM-1-2026",
        "objeto de contratacion": "Bien",
        "descripcion de objeto": "Adquisicion de luminarias solares",
        "vr / ve / cuantia de la contratacion": "S/ 80,000.00",
    }

    opportunity = SeaceScraper._normalize(row, SearchQuery(keyword="solar"))

    assert opportunity["source"] == "procedimientos_seleccion"
    assert opportunity["seace_code"] == "AS-SM-1-2026"
    assert opportunity["title"] == "Adquisicion de luminarias solares"
    assert opportunity["entity_name"] == "Municipalidad Distrital"
    assert opportunity["estimated_amount"] == "S/ 80,000.00"


def test_normalize_uses_query_department_when_table_has_no_region():
    opportunity = SeaceScraper._normalize(
        {"source": "procedimientos_seleccion", "nomenclatura": "LP-001", "descripcion de objeto": "Panel solar"},
        SearchQuery(keyword="solar", department="TACNA"),
    )

    assert opportunity["region"] == "TACNA"


def test_has_identity_rejects_blank_rows():
    assert SeaceScraper._has_identity({"title": "", "description": None, "seace_code": None}) is False
    assert SeaceScraper._has_identity({"title": "Panel solar"}) is True


def test_page_count_from_primefaces_text():
    assert SeaceScraper._page_count_from_text("[ Mostrando de 1 a 15 del total 73 - Pagina: 1/5 ]") == 5
    assert SeaceScraper._page_count_from_text("1 de 1") == 1
    assert SeaceScraper._page_count_from_text("") == 1


def test_fallback_search_url_includes_seace_code():
    url = SeaceScraper._fallback_search_url("LP-001-2026")

    assert "buscadorPublico.xhtml" in url
    assert "LP-001-2026" in url


def test_normalize_openegocio_row_maps_api_fields():
    row = {
        "idProcedimiento": 1218601,
        "detEntidad": "Municipalidad Distrital",
        "detTipoProceso": "Licitacion Publica Abreviada",
        "nomenclatura": "LP-ABR-15-2026-MDCGAL-1",
        "detObjeto": "Bien",
        "detItem": "ADQUISICION DE PANELES SOLARES 615W",
        "detCubso": "PANEL SOLAR DE 75 W",
        "valorReferencialItem": "---",
        "fechaConvocatoria": "22/05/2026 16:33:00",
        "fechaFin": "01/06/2026 23:59:00",
        "nroItem": "1",
        "sintesisProceso": "Implementacion de paneles solares",
    }

    opportunity = SeaceScraper._normalize_openegocio_row(row, SearchQuery(keyword="solar", department="TACNA"))

    assert opportunity["source"] == "seace_oportunidades_negocio"
    assert opportunity["seace_code"] == "LP-ABR-15-2026-MDCGAL-1#1"
    assert opportunity["title"] == "ADQUISICION DE PANELES SOLARES 615W"
    assert opportunity["entity_name"] == "Municipalidad Distrital"
    assert opportunity["region"] == "TACNA"
    assert opportunity["estimated_amount"] == ""
    assert "1218601" in opportunity["seace_url"]


def test_normalize_oece_row_maps_api_fields():
    row = {
        "idContrato": 72260,
        "desContratacion": "CM-1312-2026-BIENES-UA-UNALM",
        "nomEntidad": "UNIVERSIDAD NACIONAL AGRARIA LA MOLINA",
        "nomObjetoContrato": "Bien",
        "desObjetoContrato": "PANEL SOLAR",
        "fecPublica": "15/06/2026 14:55:28",
        "fecFinCotizacion": "17/06/2026 12:00:00",
        "nomEstadoContrato": "En Evaluacion",
        "cotizar": True,
    }
    detail = {
        "uitContratoCompletoProjection": {
            "idContrato": 72260,
            "desCcmn": "ADQUISICION DE UNA UNIDAD DE PANEL SOLAR DE 400 W",
        },
        "uitContratoItemProjectionList": [
            {
                "nomCubso": "PANEL SOLAR DE 400 W",
                "descripcionItem": "Potencia nominal minima 400 W",
                "nomDistrito": "LIMA/LIMA/LA MOLINA",
            }
        ],
    }
    files = [{"idContratoArchivo": 282562, "nombre": "PC 1312.pdf"}]

    opportunity = SeaceScraper._normalize_oece_row(row, SearchQuery(keyword="solar"), detail=detail, files=files)

    assert opportunity["source"] == "oece_contratos_menores"
    assert opportunity["seace_code"] == "CM-1312-2026-BIENES-UA-UNALM#72260"
    assert opportunity["title"] == "PANEL SOLAR"
    assert opportunity["entity_name"] == "UNIVERSIDAD NACIONAL AGRARIA LA MOLINA"
    assert opportunity["region"] == "LIMA"
    assert opportunity["procedure_type"] == "Contratacion Menor (<= 8 UIT) - En Evaluacion"
    assert opportunity["publication_date"] == "15/06/2026 14:55:28"
    assert opportunity["deadline"] == "17/06/2026 12:00:00"
    assert opportunity["seace_url"].endswith("/72260")
    assert opportunity["requirement_url"].endswith("/archivo/archivos-publico/descargar-archivo-contrato/282562")
    assert opportunity["quote_url"].endswith("/72260")


def test_search_oece_uses_public_prod6_flow(monkeypatch):
    class Response:
        def __init__(self, payload):
            self.payload = payload
            self.ok = True
            self.status_code = 200
            self.text = ""
            self.url = "https://prod6.seace.gob.pe"

        def json(self):
            return self.payload

    def fake_get(url, params=None, **kwargs):
        if url.endswith("/buscadorpublico/contrataciones/buscador"):
            assert params["codigo_departamento"] == "15"
            return Response(
                {
                    "data": [
                        {
                            "idContrato": 72260,
                            "desContratacion": "CM-1312-2026-BIENES-UA-UNALM",
                            "nomEntidad": "UNIVERSIDAD NACIONAL AGRARIA LA MOLINA",
                            "nomObjetoContrato": "Bien",
                            "desObjetoContrato": "PANEL SOLAR",
                            "fecPublica": "15/06/2026 14:55:28",
                            "fecFinCotizacion": "17/06/2026 12:00:00",
                        }
                    ],
                    "pageable": {"pageNumber": 1, "pageSize": 50, "totalElements": 1},
                }
            )
        if url.endswith("/buscadorpublico/contrataciones/listar-completo"):
            assert params == {"id_contrato": "72260"}
            return Response({"uitContratoItemProjectionList": [{"nomDistrito": "LIMA/LIMA/LA MOLINA"}]})
        if "/archivo/archivos-publico/listar-archivos-contrato/72260/" in url:
            return Response([{"idContratoArchivo": 282562, "nombre": "PC 1312.pdf"}])
        raise AssertionError(f"Unexpected URL {url}")

    monkeypatch.setattr("app.seace.scraper.requests.get", fake_get)
    monkeypatch.setattr("app.seace.scraper.settings.seace_request_delay_seconds", 0)
    monkeypatch.setattr("app.seace.scraper.settings.oece_enabled", True)
    monkeypatch.setattr("app.seace.scraper.settings.oece_page_size", 50)
    monkeypatch.setattr("app.seace.scraper.settings.oece_max_pages", 0)
    monkeypatch.setattr("app.seace.scraper.settings.oece_fetch_details", True)
    monkeypatch.setattr("app.seace.scraper.settings.oece_fetch_files", True)

    results = SeaceScraper()._search_oece_contratos_menores(SearchQuery(keyword="solar", department="LIMA"))

    assert len(results) == 1
    assert results[0]["seace_code"] == "CM-1312-2026-BIENES-UA-UNALM#72260"
    assert results[0]["requirement_url"].endswith("/282562")


def test_oece_unauthorized_is_logged_and_omitted(monkeypatch, caplog):
    class Response:
        status_code = 401
        ok = False
        text = '{"error":"unauthorized"}'

        def json(self):
            return {"error": "unauthorized"}

    monkeypatch.setattr("app.seace.scraper.requests.get", lambda *args, **kwargs: Response())
    monkeypatch.setattr("app.seace.scraper.settings.oece_enabled", True)

    with caplog.at_level("ERROR"):
        results = SeaceScraper()._search_oece_contratos_menores(SearchQuery(keyword="solar", department="LIMA"))

    assert results == []
    assert "HTTP 401" in caplog.text


def test_openegocio_request_error_skips_object_code(monkeypatch, caplog):
    monkeypatch.setattr("app.seace.scraper.settings.seace_object_codes", ["62"])
    monkeypatch.setattr("app.seace.scraper.settings.seace_request_delay_seconds", 0)

    def fail(*args, **kwargs):
        raise requests.ConnectionError("SEACE unavailable")

    monkeypatch.setattr("app.seace.scraper.requests.get", fail)

    with caplog.at_level("ERROR"):
        results = SeaceScraper()._search_openegocio(SearchQuery(keyword="solar", department="LIMA"))

    assert results == []
    assert "No se pudo consultar SEACE OpenNegocio" in caplog.text


def test_openegocio_http_error_skips_object_code(monkeypatch, caplog):
    class Response:
        ok = False
        status_code = 503
        text = "service unavailable"

    monkeypatch.setattr("app.seace.scraper.settings.seace_object_codes", ["62"])
    monkeypatch.setattr("app.seace.scraper.settings.seace_request_delay_seconds", 0)
    monkeypatch.setattr("app.seace.scraper.requests.get", lambda *args, **kwargs: Response())

    with caplog.at_level("WARNING"):
        results = SeaceScraper()._search_openegocio(SearchQuery(keyword="solar", department="LIMA"))

    assert results == []
    assert "HTTP 503" in caplog.text


def _oece_response(status, payload):
    response = requests.Response()
    response.status_code = status
    response.url = "https://prod6.seace.gob.pe/test"
    response._content = json.dumps(payload).encode()
    return response


@pytest.mark.parametrize("status", [401, 403, 429])
def test_oece_rejection_stops_remaining_queries_but_keeps_seace(monkeypatch, status):
    calls = []

    def reject(url, **kwargs):
        calls.append(url)
        return _oece_response(status, {"message": "Forbidden", "RequestId": "request-123"})

    monkeypatch.setattr("app.seace.scraper.requests.get", reject)
    monkeypatch.setattr("app.seace.scraper.settings.oece_enabled", True)
    monkeypatch.setattr("app.seace.scraper.settings.seace_source", "openegocio")
    monkeypatch.setattr(SeaceScraper, "_search_openegocio", lambda self, query: [{"title": query.keyword}])
    scraper = SeaceScraper()

    assert scraper.search(SearchQuery("solar", "CUSCO")) == [{"title": "solar"}]
    assert scraper.search(SearchQuery("electrico", "PUNO")) == [{"title": "electrico"}]
    assert len(calls) == 1
    assert f"HTTP {status}" in scraper.oece_error
    assert "request-123" in scraper.oece_error

    # A new scan can retry the source; a rejection does not disable it permanently.
    SeaceScraper().search(SearchQuery("solar", "CUSCO"))
    assert len(calls) == 2


def test_oece_delay_applies_to_search_details_and_files(monkeypatch):
    clock = [10.0]
    starts = []
    sleeps = []

    def sleep(seconds):
        sleeps.append(seconds)
        clock[0] += seconds

    def get(url, **kwargs):
        starts.append(clock[0])
        clock[0] += 0.25
        return _oece_response(200, [])

    monkeypatch.setattr("app.seace.scraper.requests.get", get)
    monkeypatch.setattr("app.seace.scraper.time.monotonic", lambda: clock[0])
    monkeypatch.setattr("app.seace.scraper.time.sleep", sleep)
    monkeypatch.setattr("app.seace.scraper.settings.seace_request_delay_seconds", 2)
    monkeypatch.setattr("app.seace.scraper.settings.oece_enabled", True)
    scraper = SeaceScraper()
    scraper._search_oece_contratos_menores(SearchQuery("solar"))
    scraper._fetch_oece_detail("123")
    scraper._fetch_oece_files("123")

    assert starts == [10.0, 12.25, 14.5, 16.75]
    assert sleeps == [2, 2, 2]


def test_oece_rejected_detail_keeps_listing_but_skips_files_and_next_page(monkeypatch):
    calls = []

    def get(url, **kwargs):
        calls.append(url)
        if len(calls) == 1:
            return _oece_response(200, {
                "data": [{"idContrato": 123, "desObjetoContrato": "Panel solar"}],
                "pageable": {"totalElements": 2},
            })
        return _oece_response(403, {"RequestId": "blocked-detail"})

    monkeypatch.setattr("app.seace.scraper.requests.get", get)
    monkeypatch.setattr("app.seace.scraper.settings.seace_request_delay_seconds", 0)
    monkeypatch.setattr("app.seace.scraper.settings.oece_enabled", True)
    monkeypatch.setattr("app.seace.scraper.settings.oece_page_size", 1)
    monkeypatch.setattr("app.seace.scraper.settings.oece_max_pages", 0)
    monkeypatch.setattr("app.seace.scraper.settings.oece_fetch_details", True)
    monkeypatch.setattr("app.seace.scraper.settings.oece_fetch_files", True)
    scraper = SeaceScraper()

    results = scraper._search_oece_contratos_menores(SearchQuery("solar"))

    assert len(calls) == 2
    assert results[0]["title"] == "Panel solar"
    assert results[0]["requirement_url"] is None
    assert "blocked-detail" in scraper.oece_error


@pytest.mark.parametrize("failure", ["connection", "invalid_json", "invalid_shape"])
def test_oece_errors_are_not_treated_as_empty_success(monkeypatch, failure):
    def get(url, **kwargs):
        if failure == "connection":
            raise requests.ConnectionError("unavailable")
        response = _oece_response(200, {"unexpected": True})
        if failure == "invalid_json":
            response._content = b"not JSON"
        return response

    monkeypatch.setattr("app.seace.scraper.requests.get", get)
    monkeypatch.setattr("app.seace.scraper.settings.oece_enabled", True)
    scraper = SeaceScraper()

    assert scraper._search_oece_contratos_menores(SearchQuery("solar")) == []
    assert scraper.oece_error is not None
