from conftest import make_pdf, make_scanned_pdf

from app.ml.classifier import get_classifier
from app.ml.preprocessing import normalize_text

# Synthetic texts written for the tests (not taken from the training corpus).
CONTRATO = """CONTRATO DE ARRENDAMIENTO
Conste por el presente documento el contrato de arrendamiento que celebran de una parte EL ARRENDADOR
y de la otra parte EL ARRENDATARIO. PRIMERA: EL ARRENDADOR da en arrendamiento el inmueble ubicado en Lima.
SEGUNDA: La renta mensual asciende a S/ 2,500.00 pagadera por adelantado. TERCERA: El plazo del contrato es de
doce meses. CUARTA: EL ARRENDATARIO entrega una garantía equivalente a dos meses de renta.
En señal de conformidad, las partes firman el presente contrato."""

CONCILIACION = """SOLICITUD DE CONCILIACIÓN
Señor Director del Centro de Conciliación: Yo, solicitante identificado con DNI, solicito se invite a conciliar
a la parte invitada. Materia a conciliar: obligación de dar suma de dinero. Hechos: el invitado no devolvió
el préstamo. Pretensión: que el invitado pague la deuda. Solicito se fije fecha para la audiencia de conciliación."""

GIBBERISH = "Lorem ipsum dolor sit amet consectetur adipiscing elit sed do eiusmod tempor incididunt " * 3


def _upload(client, headers, text, name="doc.pdf"):
    body = client.post(
        "/api/documents", headers=headers, files=[("files", (name, make_pdf(text), "application/pdf"))]
    ).json()
    return body["results"][0]["document"]["id"]


def test_model_artifact_is_available():
    classifier = get_classifier()
    assert classifier is not None
    assert len(classifier.labels) == 8
    prediction = classifier.predict(CONTRATO)
    assert prediction.label == "contrato"
    assert abs(sum(p for _, p in prediction.top) - 1) < 0.5  # top-3 of a probability distribution


def test_normalize_text():
    assert normalize_text("CLÁUSULA Nº 3: Señor   Pérez") == "clausula no señor perez"


def test_pipeline_classifies_uploaded_document(client, register):
    headers = register()
    doc_id = _upload(client, headers, CONTRATO)
    doc = client.get(f"/api/documents/{doc_id}", headers=headers).json()

    assert doc["category"]["slug"] == "contrato"
    classification = doc["classification"]
    assert classification["manually_corrected"] is False
    assert 0 < classification["confidence"] <= 1
    assert classification["model_version"].startswith("tfidf-logreg-")
    assert classification["top_predictions"][0]["slug"] == "contrato"
    assert doc["needs_review"] == (classification["confidence"] < 0.6)


def test_distinguishes_similar_categories(client, register):
    headers = register()
    doc_id = _upload(client, headers, CONCILIACION)
    doc = client.get(f"/api/documents/{doc_id}", headers=headers).json()
    assert doc["category"]["slug"] == "solicitud_conciliacion"


def test_low_confidence_goes_to_review(client, register):
    headers = register()
    doc_id = _upload(client, headers, GIBBERISH)
    doc = client.get(f"/api/documents/{doc_id}", headers=headers).json()
    assert doc["needs_review"] is True

    pending = client.get("/api/documents", headers=headers, params={"needs_review": "true"}).json()
    assert [d["id"] for d in pending["items"]] == [doc_id]


def test_scanned_document_is_not_classified(client, register):
    headers = register()
    body = client.post(
        "/api/documents", headers=headers, files=[("files", ("scan.pdf", make_scanned_pdf(), "application/pdf"))]
    ).json()
    doc = client.get(f"/api/documents/{body['results'][0]['document']['id']}", headers=headers).json()
    assert doc["classification"] is None
    assert doc["category"] is None
    assert doc["needs_review"] is True


def test_manual_correction_wins_over_reprocessing(client, register):
    headers = register()
    doc_id = _upload(client, headers, GIBBERISH)
    categories = {c["slug"]: c["id"] for c in client.get("/api/categories", headers=headers).json()}

    res = client.patch(
        f"/api/documents/{doc_id}/classification", headers=headers, json={"category_id": categories["informe"]}
    )
    assert res.status_code == 200
    assert res.json()["manually_corrected"] is True

    doc = client.get(f"/api/documents/{doc_id}", headers=headers).json()
    assert doc["category"]["slug"] == "informe"
    assert doc["needs_review"] is False

    assert client.post(f"/api/documents/{doc_id}/process", headers=headers).status_code == 202
    doc = client.get(f"/api/documents/{doc_id}", headers=headers).json()
    assert doc["category"]["slug"] == "informe"
    assert doc["needs_review"] is False
    assert len(doc["classifications"]) == 3  # prediction, correction, new prediction

    actions = [a["action"] for a in client.get("/api/activity", headers=headers).json()["items"]]
    assert "classification.correct" in actions


def test_reclassify_endpoint(client, register):
    headers = register()
    doc_id = _upload(client, headers, CONTRATO)
    res = client.post(f"/api/documents/{doc_id}/classify", headers=headers)
    assert res.status_code == 200
    assert res.json()["category"]["slug"] == "contrato"


def test_correction_rejects_unknown_category(client, register):
    headers = register()
    doc_id = _upload(client, headers, CONTRATO)
    res = client.patch(f"/api/documents/{doc_id}/classification", headers=headers, json={"category_id": 999})
    assert res.status_code == 422


def test_classification_respects_ownership(client, register):
    owner = register("owner@example.com")
    intruder = register("intruder@example.com", "Intruso")
    doc_id = _upload(client, owner, CONTRATO)
    assert client.post(f"/api/documents/{doc_id}/classify", headers=intruder).status_code == 404
    res = client.patch(f"/api/documents/{doc_id}/classification", headers=intruder, json={"category_id": 1})
    assert res.status_code == 404


def test_metrics_endpoint(client, register):
    headers = register()
    metrics = client.get("/api/classification/metrics", headers=headers).json()
    assert metrics["model_loaded"] is True
    assert metrics["dataset"]["synthetic"] is True
    unseen = metrics["evaluations"]["unseen_templates"]
    assert 0 <= unseen["accuracy"] <= 1
    assert len(unseen["confusion_matrix"]) == len(metrics["labels"])
    assert sum(map(sum, unseen["confusion_matrix"])) == unseen["samples"]
    assert client.get("/api/classification/metrics").status_code == 401
