"""Document processing pipeline executed in a background thread pool.

Each document is claimed atomically (pending -> processing) so it is never
processed twice at the same time. Transient failures are retried up to
MAX_PROCESSING_ATTEMPTS; invalid files fail immediately.
"""

import logging
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.models import (
    ActivityResult,
    Document,
    DocumentPage,
    DocumentStatus,
    JobStatus,
    ProcessingJob,
)
from app.models.base import utcnow
from app.services import storage
from app.services.activity import Action, log_activity
from app.services.classification import classify_document
from app.services.entities import extract_document_entities
from app.services.pdf_extraction import (
    PdfValidationError,
    extract_pages,
    is_scanned_document,
)

logger = logging.getLogger(__name__)

PERMANENT_ERRORS = (PdfValidationError, FileNotFoundError)

_executor: ThreadPoolExecutor | None = None


def _extract_text(db: Session, document: Document) -> None:
    pages = extract_pages(storage.resolve(document.file_path))
    db.execute(delete(DocumentPage).where(DocumentPage.document_id == document.id))
    db.add_all(
        DocumentPage(
            document_id=document.id,
            page_number=p.page_number,
            text=p.text,
            char_count=len(p.text),
            needs_ocr=p.needs_ocr,
        )
        for p in pages
    )
    document.page_count = len(pages)
    document.is_scanned = is_scanned_document(pages)
    document.extracted_text = "\n\n".join(p.text for p in pages if p.text)
    db.flush()


def _classify(db: Session, document: Document) -> None:
    classify_document(db, document)


def _extract_entities(db: Session, document: Document) -> None:
    extract_document_entities(db, document)


# Ordered steps of the pipeline. A later phase appends embeddings.
STEPS: list[Callable[[Session, Document], None]] = [_extract_text, _classify, _extract_entities]


def _claim(db: Session, document_id: int) -> bool:
    result = db.execute(
        update(Document)
        .where(Document.id == document_id, Document.status == DocumentStatus.PENDING)
        .values(status=DocumentStatus.PROCESSING, error_message=None)
    )
    db.commit()
    return result.rowcount == 1


def process_document(document_id: int) -> None:
    """Run every pipeline step for one document, recording a ProcessingJob."""
    settings = get_settings()
    with SessionLocal() as db:
        if not _claim(db, document_id):
            logger.info("Document %s is not pending; skipping", document_id)
            return

        document = db.get(Document, document_id)
        job = ProcessingJob(document_id=document_id, status=JobStatus.RUNNING, started_at=utcnow())
        db.add(job)
        db.commit()
        started = time.perf_counter()
        error: str | None = None

        for attempt in range(1, settings.max_processing_attempts + 1):
            job.attempts = attempt
            try:
                for step in STEPS:
                    step(db, document)
                error = None
                break
            except PERMANENT_ERRORS as exc:
                db.rollback()
                error = str(exc) or "Archivo no disponible"
                break
            except Exception as exc:  # transient: retry with backoff
                db.rollback()
                logger.exception("Processing attempt %s failed for document %s", attempt, document_id)
                error = f"Error de procesamiento: {type(exc).__name__}"
                if attempt < settings.max_processing_attempts:
                    time.sleep(0.5 * 2 ** (attempt - 1))

        now = utcnow()
        job.completed_at = now
        job.duration_ms = int((time.perf_counter() - started) * 1000)
        if error is None:
            job.status = JobStatus.COMPLETED
            document.status = DocumentStatus.COMPLETED
            document.processed_at = now
        else:
            job.status = JobStatus.FAILED
            job.error_message = error[:500]
            document.status = DocumentStatus.ERROR
            document.error_message = error[:500]
        log_activity(
            db,
            user_id=document.user_id,
            action=Action.PROCESS,
            result=ActivityResult.SUCCESS if error is None else ActivityResult.FAILURE,
            resource_type="document",
            resource_id=document.id,
            detail=error,
            commit=False,
        )
        db.commit()


def enqueue(document_id: int) -> None:
    if get_settings().processing_mode == "inline":
        process_document(document_id)
        return
    global _executor
    if _executor is None:
        _executor = ThreadPoolExecutor(
            max_workers=get_settings().processing_workers, thread_name_prefix="pipeline"
        )
    _executor.submit(process_document, document_id)


def resume_pending() -> None:
    """On startup, requeue documents left pending or interrupted mid-processing."""
    with SessionLocal() as db:
        db.execute(
            update(Document)
            .where(Document.status == DocumentStatus.PROCESSING)
            .values(status=DocumentStatus.PENDING)
        )
        db.commit()
        ids = db.scalars(select(Document.id).where(Document.status == DocumentStatus.PENDING)).all()
    for document_id in ids:
        enqueue(document_id)


def shutdown() -> None:
    global _executor
    if _executor is not None:
        _executor.shutdown(wait=True, cancel_futures=False)
        _executor = None
