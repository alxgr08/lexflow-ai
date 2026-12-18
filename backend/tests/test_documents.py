from conftest import make_pdf, make_scanned_pdf

from app.core.config import get_settings
from app.services import storage

CONTRACT = "CONTRATO DE LOCACIÓN DE SERVICIOS\nEl presente contrato se celebra entre las partes."


def test_upload_extracts_text_per_page(client, register, upload):
    headers = register()
    body = upload(headers, make_pdf(CONTRACT, "Segunda página: cláusula de arbitraje."))
    assert body["created"] == 1
    doc_id = body["results"][0]["document"]["id"]

    detail = client.get(f"/api/documents/{doc_id}", headers=headers).json()
    assert detail["status"] == "completed"
    assert detail["page_count"] == 2
    assert [p["page_number"] for p in detail["pages"]] == [1, 2]
    assert "CONTRATO DE LOCACIÓN" in detail["pages"][0]["text"]
    assert "arbitraje" in detail["pages"][1]["text"]
    assert detail["jobs"][0]["status"] == "completed"
    assert detail["is_scanned"] is False


def test_scanned_pdf_is_flagged(client, register, upload):
    headers = register()
    doc_id = upload(headers, make_scanned_pdf(), "escaneado.pdf")["results"][0]["document"]["id"]
    detail = client.get(f"/api/documents/{doc_id}", headers=headers).json()
    assert detail["is_scanned"] is True
    assert detail["pages"][0]["needs_ocr"] is True


def test_rejects_invalid_files(client, register):
    headers = register()
    files = [
        ("files", ("notas.txt", b"hola", "text/plain")),
        ("files", ("falso.pdf", b"esto no es un pdf", "application/pdf")),
        ("files", ("vacio.pdf", b"", "application/pdf")),
    ]
    body = client.post("/api/documents", headers=headers, files=files).json()
    assert body["rejected"] == 3
    assert body["created"] == 0
    assert client.get("/api/documents", headers=headers).json()["total"] == 0


def test_rejects_oversized_file(client, register):
    headers = register()
    big = make_pdf("x") + b"0" * (get_settings().max_upload_bytes + 1)
    body = client.post("/api/documents", headers=headers, files=[("files", ("grande.pdf", big, "application/pdf"))]).json()
    assert body["rejected"] == 1
    assert "límite" in body["results"][0]["message"]


def test_rejects_too_many_files(client, register):
    headers = register()
    pdf = make_pdf("a")
    files = [("files", (f"f{i}.pdf", pdf, "application/pdf")) for i in range(4)]
    res = client.post("/api/documents", headers=headers, files=files)
    assert res.status_code == 422
    assert res.json()["error"]["code"] == "too_many_files"


def test_duplicate_detected_by_hash(client, register, upload):
    headers = register()
    pdf = make_pdf(CONTRACT)
    upload(headers, pdf, "original.pdf")
    body = upload(headers, pdf, "copia-con-otro-nombre.pdf")
    assert body["duplicates"] == 1
    assert body["results"][0]["status"] == "duplicate"


def test_multiple_upload(client, register):
    headers = register()
    files = [("files", (f"doc{i}.pdf", make_pdf(f"Documento número {i}"), "application/pdf")) for i in range(3)]
    body = client.post("/api/documents", headers=headers, files=files).json()
    assert body["created"] == 3


def test_documents_are_isolated_between_users(client, register, upload):
    ana = register("ana@example.com")
    beto = register("beto@example.com", "Beto")
    doc_id = upload(ana, make_pdf(CONTRACT))["results"][0]["document"]["id"]

    assert client.get("/api/documents", headers=beto).json()["total"] == 0
    for method, suffix in [("get", ""), ("get", "/download"), ("get", "/file"), ("delete", ""), ("post", "/process")]:
        res = client.request(method.upper(), f"/api/documents/{doc_id}{suffix}", headers=beto)
        assert res.status_code == 404, (method, suffix)
    res = client.patch(f"/api/documents/{doc_id}", headers=beto, json={"title": "robado"})
    assert res.status_code == 404


def test_same_file_allowed_for_different_users(client, register, upload):
    pdf = make_pdf(CONTRACT)
    assert upload(register("u1@example.com"), pdf)["created"] == 1
    assert upload(register("u2@example.com"), pdf)["created"] == 1


def test_admin_sees_all_documents(client, register, upload, admin_headers):
    upload(register("ana@example.com"), make_pdf("uno"))
    upload(register("beto@example.com"), make_pdf("dos"))
    assert client.get("/api/documents", headers=admin_headers).json()["total"] == 2


def test_search_by_content_and_filters(client, register, upload):
    headers = register()
    upload(headers, make_pdf("Acta de audiencia de conciliación"), "acta.pdf")
    upload(headers, make_pdf("Informe pericial sobre daños"), "informe.pdf")

    by_content = client.get("/api/documents", headers=headers, params={"q": "pericial"}).json()
    assert [d["filename"] for d in by_content["items"]] == ["informe.pdf"]

    by_name = client.get("/api/documents", headers=headers, params={"q": "acta"}).json()
    assert by_name["total"] == 1

    wildcard = client.get("/api/documents", headers=headers, params={"q": "%"}).json()
    assert wildcard["total"] == 0

    completed = client.get("/api/documents", headers=headers, params={"status": "completed"}).json()
    assert completed["total"] == 2
    by_title = client.get("/api/documents", headers=headers, params={"sort": "title", "order": "asc"}).json()
    assert [d["title"] for d in by_title["items"]] == ["acta", "informe"]

    paged = client.get("/api/documents", headers=headers, params={"page": 2, "page_size": 1}).json()
    assert paged["total"] == 2 and len(paged["items"]) == 1


def test_update_metadata_and_category(client, register, upload):
    headers = register()
    doc_id = upload(headers, make_pdf(CONTRACT))["results"][0]["document"]["id"]
    category = client.get("/api/categories", headers=headers).json()[0]

    res = client.patch(
        f"/api/documents/{doc_id}",
        headers=headers,
        json={"title": "Contrato de servicios", "description": "Versión firmada", "category_id": category["id"]},
    )
    assert res.status_code == 200
    assert res.json()["title"] == "Contrato de servicios"
    assert res.json()["category"]["slug"] == category["slug"]

    filtered = client.get("/api/documents", headers=headers, params={"category_id": category["id"]}).json()
    assert filtered["total"] == 1

    bad = client.patch(f"/api/documents/{doc_id}", headers=headers, json={"category_id": 9999})
    assert bad.status_code == 422


def test_download_returns_original_file(client, register, upload):
    headers = register()
    pdf = make_pdf(CONTRACT)
    doc_id = upload(headers, pdf, "mi contrato.pdf")["results"][0]["document"]["id"]
    res = client.get(f"/api/documents/{doc_id}/download", headers=headers)
    assert res.status_code == 200
    assert res.content == pdf
    assert "attachment" in res.headers["content-disposition"]


def test_delete_removes_file_and_data(client, register, upload):
    headers = register()
    doc = upload(headers, make_pdf(CONTRACT))["results"][0]["document"]
    detail = client.get(f"/api/documents/{doc['id']}", headers=headers).json()
    from app.core.database import SessionLocal
    from app.models import Document

    with SessionLocal() as db:
        path = storage.resolve(db.get(Document, doc["id"]).file_path)
    assert path.is_file() and detail["pages"]

    assert client.delete(f"/api/documents/{doc['id']}", headers=headers).status_code == 204
    assert not path.exists()
    assert client.get(f"/api/documents/{doc['id']}", headers=headers).status_code == 404


def test_reprocess_document(client, register, upload):
    headers = register()
    doc_id = upload(headers, make_pdf(CONTRACT))["results"][0]["document"]["id"]
    res = client.post(f"/api/documents/{doc_id}/process", headers=headers)
    assert res.status_code == 202
    detail = client.get(f"/api/documents/{doc_id}", headers=headers).json()
    assert detail["status"] == "completed"
    assert len(detail["jobs"]) == 2
    assert len(detail["pages"]) == 1


def test_missing_file_marks_error(client, register, upload):
    headers = register()
    doc_id = upload(headers, make_pdf(CONTRACT))["results"][0]["document"]["id"]
    from app.core.database import SessionLocal
    from app.models import Document

    with SessionLocal() as db:
        storage.delete(db.get(Document, doc_id).file_path)
    client.post(f"/api/documents/{doc_id}/process", headers=headers)
    detail = client.get(f"/api/documents/{doc_id}", headers=headers).json()
    assert detail["status"] == "error"
    assert detail["jobs"][0]["status"] == "failed"


def test_activity_is_recorded_per_user(client, register, upload, admin_headers):
    ana = register("ana@example.com")
    upload(ana, make_pdf(CONTRACT))
    register("beto@example.com", "Beto")

    actions = [e["action"] for e in client.get("/api/activity", headers=ana).json()["items"]]
    assert {"user.register", "document.upload", "document.process"} <= set(actions)

    all_events = client.get("/api/activity", headers=admin_headers).json()
    assert {e["user_name"] for e in all_events["items"]} >= {"Ana Pérez", "Beto"}
