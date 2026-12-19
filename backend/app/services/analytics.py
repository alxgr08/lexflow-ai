"""Dashboard indicators computed with SQL aggregates over the user's visible documents."""

from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from typing import Literal

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import (
    Category,
    Classification,
    Document,
    DocumentStatus,
    ExtractedEntity,
    JobStatus,
    ProcessingJob,
    User,
)

Granularity = Literal["day", "week", "month"]
CONFIDENCE_BINS = 10


@dataclass
class DashboardFilters:
    date_from: date | None = None
    date_to: date | None = None
    category_id: int | None = None
    status: DocumentStatus | None = None
    owner_id: int | None = None


def conditions(user: User, f: DashboardFilters) -> list[ColumnElement[bool]]:
    conds: list[ColumnElement[bool]] = []
    if not user.is_admin:
        conds.append(Document.user_id == user.id)
    elif f.owner_id is not None:
        conds.append(Document.user_id == f.owner_id)
    if f.date_from:
        conds.append(Document.created_at >= datetime.combine(f.date_from, time.min, tzinfo=UTC))
    if f.date_to:
        conds.append(Document.created_at < datetime.combine(f.date_to + timedelta(days=1), time.min, tzinfo=UTC))
    if f.category_id is not None:
        conds.append(Document.category_id == f.category_id)
    if f.status is not None:
        conds.append(Document.status == f.status)
    return conds


def stats(db: Session, conds: list) -> dict:
    by_status = dict(
        db.execute(select(Document.status, func.count()).where(*conds).group_by(Document.status)).all()
    )
    totals = db.execute(
        select(func.count(), func.coalesce(func.sum(Document.page_count), 0), func.coalesce(func.sum(Document.file_size), 0))
        .where(*conds)
    ).one()
    completed_conds = [*conds, Document.status == DocumentStatus.COMPLETED]
    needs_review = db.scalar(select(func.count()).where(*completed_conds, Document.needs_review.is_(True))) or 0
    auto_classified = db.scalar(
        select(func.count()).where(*completed_conds, Document.needs_review.is_(False), Document.category_id.is_not(None))
    ) or 0
    manually_reviewed = db.scalar(
        select(func.count(func.distinct(Classification.document_id)))
        .join(Document, Document.id == Classification.document_id)
        .where(*conds, Classification.manually_corrected.is_(True))
    ) or 0
    avg_ms, jobs = db.execute(
        select(func.avg(ProcessingJob.duration_ms), func.count())
        .join(Document, Document.id == ProcessingJob.document_id)
        .where(*conds, ProcessingJob.status == JobStatus.COMPLETED)
    ).one()
    entities = db.scalar(
        select(func.count())
        .select_from(ExtractedEntity)
        .join(Document, Document.id == ExtractedEntity.document_id)
        .where(*conds, ExtractedEntity.dismissed.is_(False))
    ) or 0
    completed = by_status.get(DocumentStatus.COMPLETED, 0)
    return {
        "total_documents": totals[0],
        "completed": completed,
        "pending": by_status.get(DocumentStatus.PENDING, 0) + by_status.get(DocumentStatus.PROCESSING, 0),
        "errors": by_status.get(DocumentStatus.ERROR, 0),
        "by_status": {s.value: by_status.get(s, 0) for s in DocumentStatus},
        "needs_review": needs_review,
        "auto_classified": auto_classified,
        "auto_classification_rate": round(auto_classified / completed, 4) if completed else None,
        "manually_reviewed": manually_reviewed,
        "avg_processing_ms": round(float(avg_ms)) if avg_ms is not None else None,
        "processing_jobs": jobs,
        "total_pages": int(totals[1]),
        "total_bytes": int(totals[2]),
        "extracted_entities": entities,
        "review_threshold": get_settings().classification_threshold,
    }


def by_category(db: Session, conds: list) -> list[dict]:
    counts = dict(
        db.execute(select(Document.category_id, func.count()).where(*conds).group_by(Document.category_id)).all()
    )
    rows = [
        {"category_id": c.id, "slug": c.slug, "name": c.name, "count": counts.get(c.id, 0)}
        for c in db.scalars(select(Category).order_by(Category.id))
    ]
    rows.append({"category_id": None, "slug": "sin_categoria", "name": "Sin categoría", "count": counts.get(None, 0)})
    return rows


def _period_expr(db: Session, column, granularity: Granularity):  # noqa: ANN001, ANN202
    if db.get_bind().dialect.name == "postgresql":
        return func.to_char(func.date_trunc(granularity, func.timezone("UTC", column)), "YYYY-MM-DD")
    if granularity == "day":
        return func.strftime("%Y-%m-%d", column)
    if granularity == "week":
        return func.date(column, "-6 days", "weekday 1")  # Monday of the week
    return func.strftime("%Y-%m-01", column)


def _periods(start: date, end: date, granularity: Granularity) -> list[str]:
    if granularity == "week":
        start -= timedelta(days=start.weekday())
    if granularity == "month":
        start = start.replace(day=1)
    out, current = [], start
    while current <= end:
        out.append(current.isoformat())
        if granularity == "day":
            current += timedelta(days=1)
        elif granularity == "week":
            current += timedelta(days=7)
        else:
            current = (current.replace(day=28) + timedelta(days=4)).replace(day=1)
    return out


def timeline(db: Session, conds: list, granularity: Granularity) -> list[dict]:
    """Documents uploaded and processed per period (UTC), with empty periods filled in."""
    uploaded_key = _period_expr(db, Document.created_at, granularity)
    processed_key = _period_expr(db, Document.processed_at, granularity)
    uploaded = dict(db.execute(select(uploaded_key, func.count()).where(*conds).group_by(uploaded_key)).all())
    processed = dict(
        db.execute(
            select(processed_key, func.count())
            .where(*conds, Document.processed_at.is_not(None))
            .group_by(processed_key)
        ).all()
    )
    keys = sorted(k for k in {*uploaded, *processed} if k)
    if not keys:
        return []
    start, end = date.fromisoformat(keys[0]), date.fromisoformat(keys[-1])
    return [
        {"period": p, "uploaded": uploaded.get(p, 0), "processed": processed.get(p, 0)}
        for p in _periods(start, end, granularity)
    ]


def confidence_distribution(db: Session, conds: list) -> list[dict]:
    """Histogram of the latest model confidence per document (manual corrections excluded)."""
    latest = (
        select(func.max(Classification.id).label("id"))
        .where(Classification.manually_corrected.is_(False), Classification.confidence.is_not(None))
        .group_by(Classification.document_id)
        .subquery()
    )
    confidences = db.scalars(
        select(Classification.confidence)
        .join(latest, latest.c.id == Classification.id)
        .join(Document, Document.id == Classification.document_id)
        .where(*conds)
    ).all()
    bins = [0] * CONFIDENCE_BINS
    for value in confidences:
        bins[min(int(value * CONFIDENCE_BINS), CONFIDENCE_BINS - 1)] += 1
    return [
        {"from": i / CONFIDENCE_BINS, "to": (i + 1) / CONFIDENCE_BINS, "count": count}
        for i, count in enumerate(bins)
    ]
