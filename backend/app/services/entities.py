from sqlalchemy import delete, or_, select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.ml.entities import extract_entities, normalize_value
from app.models import Document, DocumentPage, ExtractedEntity, User
from app.services.activity import Action, log_activity
from app.services.documents import get_document_for_user


def extract_document_entities(db: Session, document: Document) -> int:
    """Replace automatic entities, keeping what users created, verified or dismissed (no commit)."""
    pages = db.execute(
        select(DocumentPage.page_number, DocumentPage.text)
        .where(DocumentPage.document_id == document.id)
        .order_by(DocumentPage.page_number)
    ).all()
    keep_condition = or_(
        ExtractedEntity.source == "user", ExtractedEntity.verified.is_(True), ExtractedEntity.dismissed.is_(True)
    )
    kept = db.scalars(
        select(ExtractedEntity).where(ExtractedEntity.document_id == document.id, keep_condition)
    ).all()
    db.execute(
        delete(ExtractedEntity).where(ExtractedEntity.document_id == document.id, ~keep_condition)
    )
    known = {(e.entity_type, e.normalized_value) for e in kept}
    added = 0
    for entity, occurrences in extract_entities([(p.page_number, p.text) for p in pages]):
        if (entity.entity_type, entity.normalized) in known:
            continue
        db.add(
            ExtractedEntity(
                document_id=document.id,
                entity_type=entity.entity_type,
                value=entity.value[:500],
                normalized_value=entity.normalized[:500],
                page_number=entity.page_number,
                occurrences=occurrences,
                source="auto",
            )
        )
        added += 1
    return added


def list_entities(db: Session, document: Document, include_dismissed: bool = False) -> list[ExtractedEntity]:
    stmt = select(ExtractedEntity).where(ExtractedEntity.document_id == document.id)
    if not include_dismissed:
        stmt = stmt.where(ExtractedEntity.dismissed.is_(False))
    return list(db.scalars(stmt.order_by(ExtractedEntity.entity_type, ExtractedEntity.page_number, ExtractedEntity.id)))


def get_entity_for_user(db: Session, entity_id: int, user: User) -> ExtractedEntity:
    entity = db.get(ExtractedEntity, entity_id)
    if entity is None:
        raise NotFoundError("Dato no encontrado")
    get_document_for_user(db, entity.document_id, user)  # raises 404 if not allowed
    return entity


def _log(db: Session, user: User, entity: ExtractedEntity, detail: str) -> None:
    log_activity(
        db,
        user_id=user.id,
        action=Action.ENTITY_REVIEW,
        resource_type="document",
        resource_id=entity.document_id,
        detail=f"{detail}: {entity.entity_type}",
        commit=False,
    )


def add_entity(
    db: Session, document: Document, user: User, *, entity_type: str, value: str, page_number: int | None
) -> ExtractedEntity:
    entity = ExtractedEntity(
        document_id=document.id,
        entity_type=entity_type,
        value=value.strip(),
        normalized_value=normalize_value(entity_type, value)[:500],
        page_number=page_number,
        occurrences=1,
        source="user",
        verified=True,
    )
    db.add(entity)
    db.flush()
    _log(db, user, entity, "añadido")
    db.commit()
    db.refresh(entity)
    return entity


def update_entity(
    db: Session, entity: ExtractedEntity, user: User, *, value: str | None, entity_type: str | None, verified: bool | None
) -> ExtractedEntity:
    if value is not None or entity_type is not None:
        if entity.source == "auto":
            # Remember the original detection as dismissed so reprocessing won't bring it back.
            db.add(
                ExtractedEntity(
                    document_id=entity.document_id,
                    entity_type=entity.entity_type,
                    value=entity.value,
                    normalized_value=entity.normalized_value,
                    page_number=entity.page_number,
                    occurrences=entity.occurrences,
                    source="auto",
                    dismissed=True,
                )
            )
        entity.value = (value or entity.value).strip()
        entity.entity_type = entity_type or entity.entity_type
        entity.normalized_value = normalize_value(entity.entity_type, entity.value)[:500]
        entity.source = "user"
        entity.verified = True
        _log(db, user, entity, "corregido")
    if verified is not None:
        entity.verified = verified
        _log(db, user, entity, "verificado" if verified else "desmarcado")
    db.commit()
    db.refresh(entity)
    return entity


def dismiss_entity(db: Session, entity: ExtractedEntity, user: User) -> None:
    """User-created entities are deleted; automatic ones are hidden so reprocessing won't re-add them."""
    _log(db, user, entity, "descartado")
    if entity.source == "user":
        db.delete(entity)
    else:
        entity.dismissed = True
    db.commit()
