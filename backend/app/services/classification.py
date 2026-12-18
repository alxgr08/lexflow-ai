from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError
from app.ml.classifier import get_classifier
from app.models import Category, Classification, Document, User
from app.services.activity import Action, log_activity

MANUAL_VERSION = "manual"


def _has_manual_correction(db: Session, document_id: int) -> bool:
    return (
        db.scalar(
            select(Classification.id)
            .where(Classification.document_id == document_id, Classification.manually_corrected.is_(True))
            .limit(1)
        )
        is not None
    )


def classify_document(db: Session, document: Document) -> Classification | None:
    """Predict the category from the extracted text and store the result (no commit).

    A human correction always wins: later predictions are recorded for traceability
    but do not overwrite the category chosen by a user.
    """
    settings = get_settings()
    text = document.extracted_text or ""
    manual = _has_manual_correction(db, document.id)
    classifier = get_classifier()

    if classifier is None or sum(ch.isalnum() for ch in text) < settings.min_classification_chars:
        # Not enough text (e.g. scanned without OCR) or no model available.
        if not manual:
            document.needs_review = True
        return None

    prediction = classifier.predict(text)
    category = db.scalar(select(Category).where(Category.slug == prediction.label))
    record = Classification(
        document_id=document.id,
        category_id=category.id if category else None,
        confidence=prediction.confidence,
        top_predictions=[{"slug": label, "confidence": p} for label, p in prediction.top],
        model_version=prediction.model_version,
        manually_corrected=False,
    )
    db.add(record)
    if not manual:
        document.category_id = record.category_id
        document.needs_review = category is None or prediction.confidence < settings.classification_threshold
    return record


def reclassify(db: Session, document: Document, user: User) -> Classification:
    if not document.extracted_text:
        raise AppError(409, "no_text", "El documento aún no tiene texto extraído para clasificar")
    record = classify_document(db, document)
    if record is None:
        db.commit()
        raise AppError(
            422, "not_classifiable", "El texto es insuficiente o el modelo no está disponible; revisa manualmente"
        )
    log_activity(
        db,
        user_id=user.id,
        action=Action.CLASSIFY,
        resource_type="document",
        resource_id=document.id,
        detail=f"{record.category.slug if record.category else '?'} ({record.confidence:.2f})",
        commit=False,
    )
    db.commit()
    db.refresh(record)
    return record


def correct_category(db: Session, document: Document, category_id: int, user: User) -> Classification:
    """Record a human decision (correction or confirmation) and clear the review flag."""
    category = db.get(Category, category_id)
    if category is None:
        raise AppError(422, "invalid_category", "La categoría no existe")
    previous = document.category.slug if document.category else None
    record = Classification(
        document_id=document.id,
        category_id=category.id,
        confidence=None,
        top_predictions=None,
        model_version=MANUAL_VERSION,
        manually_corrected=True,
        user_id=user.id,
    )
    db.add(record)
    document.category_id = category.id
    document.needs_review = False
    log_activity(
        db,
        user_id=user.id,
        action=Action.CORRECT,
        resource_type="document",
        resource_id=document.id,
        detail=f"{previous or 'sin categoría'} -> {category.slug}",
        commit=False,
    )
    db.commit()
    db.refresh(record)
    return record
