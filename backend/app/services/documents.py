import hashlib
import re
from datetime import UTC, date, datetime, time, timedelta
from pathlib import PurePath

from fastapi import UploadFile
from sqlalchemy import Select, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.core.errors import AppError, NotFoundError
from app.models import Document, DocumentStatus, ExtractedEntity, User
from app.schemas.document import DocumentUpdate, SortField, UploadItemResult
from app.services import storage
from app.services.activity import Action, log_activity
from app.services.pdf_extraction import PdfValidationError, validate_pdf

_UNSAFE_NAME_CHARS = re.compile(r"[\x00-\x1f\x7f<>:\"|?*]")


def sanitize_filename(name: str | None) -> str:
    base = (name or "").replace("\\", "/").split("/")[-1]
    base = _UNSAFE_NAME_CHARS.sub("", base).strip() or "documento.pdf"
    return base[-255:]


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def get_document_for_user(db: Session, document_id: int, user: User, *, detail: bool = False) -> Document:
    """Load a document the user may access. Others' documents look like 404."""
    stmt = select(Document).where(Document.id == document_id)
    if detail:
        stmt = stmt.options(
            selectinload(Document.pages), selectinload(Document.jobs), selectinload(Document.classifications)
        )
    document = db.scalar(stmt)
    if document is None or (not user.is_admin and document.user_id != user.id):
        raise NotFoundError("Documento no encontrado")
    return document


async def _read_limited(upload: UploadFile, limit: int) -> bytes | None:
    """Read the upload, returning None if it exceeds the byte limit."""
    chunks: list[bytes] = []
    size = 0
    while chunk := await upload.read(1024 * 1024):
        size += len(chunk)
        if size > limit:
            return None
        chunks.append(chunk)
    return b"".join(chunks)


async def store_upload(db: Session, user: User, upload: UploadFile) -> tuple[UploadItemResult, int | None]:
    """Validate and persist one uploaded file. Returns the result and the new document id."""
    settings = get_settings()
    filename = sanitize_filename(upload.filename)

    def rejected(message: str) -> tuple[UploadItemResult, None]:
        return UploadItemResult(filename=filename, status="rejected", message=message), None

    if PurePath(filename).suffix.lower() != ".pdf":
        return rejected("Solo se aceptan archivos con extensión .pdf")

    content = await _read_limited(upload, settings.max_upload_bytes)
    if content is None:
        return rejected(f"El archivo supera el límite de {settings.max_upload_mb} MB")
    if not content:
        return rejected("El archivo está vacío")
    try:
        page_count = validate_pdf(content, settings.max_pdf_pages)
    except PdfValidationError as exc:
        return rejected(str(exc))

    file_hash = hashlib.sha256(content).hexdigest()
    existing = db.scalar(
        select(Document).where(Document.user_id == user.id, Document.file_hash == file_hash)
    )
    if existing is not None:
        return (
            UploadItemResult(
                filename=filename,
                status="duplicate",
                message=f"Ya existe en tus documentos como «{existing.title}»",
            ),
            None,
        )

    relative_path = storage.save_pdf(user.id, content)
    document = Document(
        user_id=user.id,
        filename=filename,
        title=PurePath(filename).stem[:255] or filename,
        file_path=relative_path,
        file_size=len(content),
        file_hash=file_hash,
        page_count=page_count,
        status=DocumentStatus.PENDING,
    )
    db.add(document)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        storage.delete(relative_path)
        return UploadItemResult(filename=filename, status="duplicate", message="Archivo duplicado"), None

    log_activity(
        db,
        user_id=user.id,
        action=Action.UPLOAD,
        resource_type="document",
        resource_id=document.id,
        detail=filename,
        commit=False,
    )
    db.commit()
    return (
        UploadItemResult(filename=filename, status="created", message="Documento cargado", document=document),
        document.id,
    )


def build_list_query(
    user: User,
    *,
    q: str | None,
    category_id: int | None,
    status: DocumentStatus | None,
    date_from: date | None,
    date_to: date | None,
    owner_id: int | None,
    needs_review: bool | None = None,
) -> Select:
    stmt = select(Document).options(selectinload(Document.classifications))
    if not user.is_admin:
        stmt = stmt.where(Document.user_id == user.id)
    elif owner_id is not None:
        stmt = stmt.where(Document.user_id == owner_id)
    if q:
        pattern = f"%{_escape_like(q.strip())}%"
        stmt = stmt.where(
            or_(
                Document.title.ilike(pattern, escape="\\"),
                Document.filename.ilike(pattern, escape="\\"),
                Document.extracted_text.ilike(pattern, escape="\\"),
                select(ExtractedEntity.id)
                .where(
                    ExtractedEntity.document_id == Document.id,
                    ExtractedEntity.dismissed.is_(False),
                    or_(
                        ExtractedEntity.value.ilike(pattern, escape="\\"),
                        ExtractedEntity.normalized_value.ilike(pattern, escape="\\"),
                    ),
                )
                .exists(),
            )
        )
    if category_id is not None:
        stmt = stmt.where(Document.category_id == category_id)
    if status is not None:
        stmt = stmt.where(Document.status == status)
    if needs_review is not None:
        stmt = stmt.where(Document.needs_review.is_(needs_review))
    if date_from is not None:
        stmt = stmt.where(Document.created_at >= datetime.combine(date_from, time.min, tzinfo=UTC))
    if date_to is not None:
        stmt = stmt.where(Document.created_at < datetime.combine(date_to + timedelta(days=1), time.min, tzinfo=UTC))
    return stmt


def list_documents(
    db: Session, stmt: Select, *, sort: SortField, order: str, page: int, page_size: int
) -> tuple[list[Document], int]:
    total = db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0
    column = getattr(Document, sort)
    ordering = column.desc() if order == "desc" else column.asc()
    items = db.scalars(
        stmt.order_by(ordering, Document.id.desc()).offset((page - 1) * page_size).limit(page_size)
    ).all()
    return list(items), total


def update_document(db: Session, document: Document, data: DocumentUpdate, user: User) -> Document:
    changes = data.model_dump(exclude_unset=True)
    if "title" in changes and not changes["title"]:
        raise AppError(422, "invalid_title", "El título no puede estar vacío")
    for field, value in changes.items():
        setattr(document, field, value)
    log_activity(
        db,
        user_id=user.id,
        action=Action.UPDATE,
        resource_type="document",
        resource_id=document.id,
        detail=", ".join(sorted(changes)) or None,
        commit=False,
    )
    db.commit()
    db.refresh(document)
    return document


def delete_document(db: Session, document: Document, user: User) -> None:
    """Remove the document, its derived data (cascade) and the stored file."""
    file_path, document_id, title = document.file_path, document.id, document.title
    db.delete(document)
    log_activity(
        db,
        user_id=user.id,
        action=Action.DELETE,
        resource_type="document",
        resource_id=document_id,
        detail=title,
        commit=False,
    )
    db.commit()
    storage.delete(file_path)


def mark_for_reprocessing(db: Session, document: Document, user: User) -> None:
    result = db.execute(
        update(Document)
        .where(
            Document.id == document.id,
            Document.status.in_([DocumentStatus.COMPLETED, DocumentStatus.ERROR]),
        )
        .values(status=DocumentStatus.PENDING, error_message=None)
    )
    if result.rowcount != 1:
        db.rollback()
        raise AppError(409, "already_processing", "El documento ya está en cola o procesándose")
    log_activity(
        db,
        user_id=user.id,
        action=Action.REPROCESS,
        resource_type="document",
        resource_id=document.id,
        commit=False,
    )
    db.commit()
