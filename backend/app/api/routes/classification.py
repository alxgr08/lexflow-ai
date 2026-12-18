from fastapi import APIRouter

from app.api.deps import CurrentUser, DbSession
from app.core.config import get_settings
from app.core.errors import AppError
from app.ml.classifier import get_classifier, load_metrics
from app.models import Classification, DocumentStatus
from app.schemas.document import ClassificationCorrection, ClassificationOut
from app.services import classification as service
from app.services.documents import get_document_for_user

router = APIRouter(tags=["classification"])


@router.post("/api/documents/{document_id}/classify", response_model=ClassificationOut)
def classify(document_id: int, db: DbSession, user: CurrentUser) -> Classification:
    """Run the classifier again on the stored text (synchronous: it takes milliseconds)."""
    document = get_document_for_user(db, document_id, user)
    if document.status != DocumentStatus.COMPLETED:
        raise AppError(409, "not_processed", "El documento debe terminar de procesarse antes de clasificarlo")
    return service.reclassify(db, document, user)


@router.patch("/api/documents/{document_id}/classification", response_model=ClassificationOut)
def correct(
    document_id: int, data: ClassificationCorrection, db: DbSession, user: CurrentUser
) -> Classification:
    """Set the category manually. Sending the predicted category confirms it."""
    document = get_document_for_user(db, document_id, user)
    return service.correct_category(db, document, data.category_id, user)


@router.get("/api/classification/metrics")
def metrics(_: CurrentUser) -> dict:
    """Evaluation results produced by `python -m app.ml.train` for the deployed model."""
    data = load_metrics()
    if data is None:
        raise AppError(404, "no_metrics", "No hay métricas: entrena el modelo con `python -m app.ml.train`")
    classifier = get_classifier()
    return {
        **data,
        "model_loaded": classifier is not None and classifier.version == data.get("model_version"),
        "review_threshold": get_settings().classification_threshold,
    }
