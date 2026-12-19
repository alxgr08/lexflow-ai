from decimal import Decimal
from io import BytesIO

import pytest
from conftest import make_pdf
from openpyxl import load_workbook

from app.ml.entities import EntityType, extract_entities, extract_regex, get_nlp, normalize_value, parse_amount

# Synthetic text written for the tests.
DEMANDA = """SOLICITUD DE ARBITRAJE
Expediente N.° 0458-2026-ARB
Lima, 15 de marzo de 2026
Señores Centro de Arbitraje
La empresa Constructora Andina del Sur S.A.C., representada por María Fernanda Quispe Rojas,
solicita el inicio del arbitraje contra la Municipalidad Distrital de Villa Esperanza por la suma de
S/ 1,250,000.50 más intereses, conforme a la Resolución Gerencial N.° 045-2025-GM.
Plazo de pago vencido el 03/01/2026. Contacto: mquispe@ejemplo.pe
Adicionalmente se reclaman US$ 15.000,00 y 250 000 soles por daños."""


def _types(entities):
    return {(e.entity_type, e.normalized) for e, _ in entities}


def test_regex_extractors():
    found = {(e.entity_type, e.normalized) for e in extract_regex(DEMANDA, 1)}
    assert (EntityType.CASE_NUMBER, "0458-2026-ARB") in found
    assert (EntityType.DATE, "2026-03-15") in found
    assert (EntityType.DATE, "2026-01-03") in found  # dd/mm/yyyy
    assert (EntityType.AMOUNT, "PEN 1250000.50") in found
    assert (EntityType.AMOUNT, "USD 15000.00") in found  # European separators
    assert (EntityType.AMOUNT, "PEN 250000.00") in found
    assert (EntityType.EMAIL, "mquispe@ejemplo.pe") in found
    assert (EntityType.REFERENCE, "resolucion gerencial 045-2025-GM") in found
    assert (EntityType.ORGANIZATION, "constructora andina del sur sac") in found
    assert (EntityType.ORGANIZATION, "municipalidad distrital de villa esperanza") in found


def test_invalid_dates_are_ignored():
    assert not [e for e in extract_regex("Fecha: 31/02/2026 y 45 de marzo de 2026", 1) if e.entity_type == "date"]


@pytest.mark.parametrize(
    ("raw", "expected"),
    [("1,250,000.50", "1250000.50"), ("15.000,00", "15000.00"), ("250 000", "250000"), ("2500", "2500")],
)
def test_parse_amount(raw, expected):
    assert parse_amount(raw) == Decimal(expected)


@pytest.mark.skipif(get_nlp() is None, reason="spaCy model not installed")
def test_person_extraction_filters_legal_words():
    entities = _types(extract_entities([(1, DEMANDA)]))
    assert (EntityType.PERSON, "maria fernanda quispe rojas") in entities
    persons = {v for t, v in entities if t == EntityType.PERSON}
    assert not persons & {"convenio", "senores centro de arbitraje", "solicitud de arbitraje"}


def test_entities_are_deduplicated_with_first_page():
    entities = extract_entities([(1, "Pago de S/ 100.00"), (2, "Reitero el pago de S/ 100.00")])
    amounts = [(e, n) for e, n in entities if e.entity_type == EntityType.AMOUNT]
    assert len(amounts) == 1
    assert amounts[0][0].page_number == 1 and amounts[0][1] == 2


def test_normalize_user_values():
    assert normalize_value("amount", "S/ 1,000.00") == "PEN 1000.00"
    assert normalize_value("date", "5 de mayo de 2026") == "2026-05-05"
    assert normalize_value("person", "  José Pérez ") == "jose perez"


def _upload(client, headers, *pages):
    res = client.post(
        "/api/documents", headers=headers, files=[("files", ("demanda.pdf", make_pdf(*pages), "application/pdf"))]
    )
    assert res.status_code == 201, res.text
    return res.json()["results"][0]["document"]["id"]


def test_pipeline_stores_entities_with_page(client, register):
    headers = register()
    doc_id = _upload(client, headers, "Portada del expediente", DEMANDA)
    entities = client.get(f"/api/documents/{doc_id}/entities", headers=headers).json()
    case = next(e for e in entities if e["entity_type"] == "case_number")
    assert case["normalized_value"] == "0458-2026-ARB"
    assert case["page_number"] == 2
    assert case["source"] == "auto" and case["verified"] is False


def test_entity_review_survives_reprocessing(client, register):
    headers = register()
    doc_id = _upload(client, headers, DEMANDA)
    entities = client.get(f"/api/documents/{doc_id}/entities", headers=headers).json()
    email = next(e for e in entities if e["entity_type"] == "email")
    amount = next(e for e in entities if e["normalized_value"] == "USD 15000.00")
    date = next(e for e in entities if e["normalized_value"] == "2026-03-15")

    assert client.patch(f"/api/entities/{amount['id']}", headers=headers, json={"verified": True}).status_code == 200
    fixed = client.patch(f"/api/entities/{date['id']}", headers=headers, json={"value": "16 de marzo de 2026"})
    assert fixed.json()["normalized_value"] == "2026-03-16" and fixed.json()["source"] == "user"
    assert client.delete(f"/api/entities/{email['id']}", headers=headers).status_code == 204
    added = client.post(
        f"/api/documents/{doc_id}/entities",
        headers=headers,
        json={"entity_type": "person", "value": "Árbitro Único Demo", "page_number": 1},
    )
    assert added.status_code == 201

    assert client.post(f"/api/documents/{doc_id}/process", headers=headers).status_code in (200, 202)
    after = client.get(f"/api/documents/{doc_id}/entities", headers=headers).json()
    values = {(e["entity_type"], e["normalized_value"]): e for e in after}
    assert ("email", "mquispe@ejemplo.pe") not in values  # dismissed stays dismissed
    assert values[("amount", "USD 15000.00")]["verified"] is True
    assert ("date", "2026-03-16") in values
    assert ("date", "2026-03-15") not in values  # the original detection is not re-added
    assert ("person", "arbitro unico demo") in values
    assert len(values) == len(after)

    activity = client.get("/api/activity", headers=headers).json()
    assert any(a["action"] == "entity.review" for a in activity["items"])


def test_entities_are_private(client, register):
    owner, other = register(), register("otro@example.com", "Otro")
    doc_id = _upload(client, owner, DEMANDA)
    entity_id = client.get(f"/api/documents/{doc_id}/entities", headers=owner).json()[0]["id"]
    assert client.get(f"/api/documents/{doc_id}/entities", headers=other).status_code == 404
    assert client.patch(f"/api/entities/{entity_id}", headers=other, json={"verified": True}).status_code == 404
    assert client.delete(f"/api/entities/{entity_id}", headers=other).status_code == 404


def test_entity_validation(client, register):
    headers = register()
    doc_id = _upload(client, headers, DEMANDA)
    bad = client.post(f"/api/documents/{doc_id}/entities", headers=headers, json={"entity_type": "x", "value": "a"})
    assert bad.status_code == 422


def test_search_matches_entities(client, register):
    headers = register()
    doc_id = _upload(client, headers, DEMANDA)
    res = client.get("/api/documents", headers=headers, params={"q": "PEN 1250000"}).json()
    assert [d["id"] for d in res["items"]] == [doc_id]


def test_dashboard_reflects_real_data(client, register, admin_headers):
    headers = register()
    _upload(client, headers, DEMANDA)
    _upload(client, headers, "Documento breve")
    stats = client.get("/api/dashboard/stats", headers=headers).json()
    assert stats["total_documents"] == 2 and stats["completed"] == 2
    assert stats["needs_review"] >= 1  # the short one cannot be classified
    assert stats["extracted_entities"] > 5
    assert stats["avg_processing_ms"] is not None

    categories = client.get("/api/dashboard/categories", headers=headers).json()
    assert sum(c["count"] for c in categories) == 2
    timeline = client.get("/api/dashboard/timeline", headers=headers, params={"granularity": "week"}).json()
    assert sum(t["uploaded"] for t in timeline) == 2
    assert sum(b["count"] for b in client.get("/api/dashboard/confidence", headers=headers).json()) >= 1

    other = register("otro@example.com", "Otro")
    assert client.get("/api/dashboard/stats", headers=other).json()["total_documents"] == 0
    assert client.get("/api/dashboard/stats", headers=admin_headers).json()["total_documents"] == 2
    assert client.get("/api/dashboard/stats", headers=headers, params={"date_from": "2100-01-01"}).json()[
        "total_documents"
    ] == 0
    assert client.get("/api/users", headers=headers).status_code == 403
    assert len(client.get("/api/users", headers=admin_headers).json()) >= 2


def test_excel_and_csv_reports(client, register):
    headers = register()
    _upload(client, headers, DEMANDA)
    res = client.get("/api/reports/excel", headers=headers)
    assert res.status_code == 200
    assert res.headers["content-type"].startswith("application/vnd.openxmlformats")
    assert "attachment" in res.headers["content-disposition"]
    workbook = load_workbook(BytesIO(res.content))
    assert workbook.sheetnames == ["Documentos", "Datos extraídos", "Indicadores", "Por categoría"]
    assert workbook["Documentos"].max_row == 2
    assert workbook["Datos extraídos"].max_row > 5

    csv = client.get("/api/reports/csv", headers=headers, params={"q": "no-existe"})
    assert csv.status_code == 200
    text = csv.content.decode("utf-8-sig")
    assert text.splitlines()[0].startswith("ID,Título")
    assert len(text.splitlines()) == 1  # filters apply: header only

    assert client.get("/api/reports/csv").status_code == 401
