from datetime import UTC, date, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import select

from app.api.deps import AdminUser, CurrentUser, DbSession
from app.models import DocumentStatus, User
from app.services import analytics, reports
from app.services.activity import Action, log_activity
from app.services.documents import build_list_query

router = APIRouter(tags=["analytics"])


def dashboard_filters(
    date_from: date | None = None,
    date_to: date | None = None,
    category_id: int | None = None,
    status: DocumentStatus | None = None,
    owner_id: Annotated[int | None, Query(description="Solo administradores")] = None,
) -> analytics.DashboardFilters:
    return analytics.DashboardFilters(date_from, date_to, category_id, status, owner_id)


Filters = Annotated[analytics.DashboardFilters, Depends(dashboard_filters)]


@router.get("/api/dashboard/stats")
def dashboard_stats(db: DbSession, user: CurrentUser, filters: Filters) -> dict:
    return analytics.stats(db, analytics.conditions(user, filters))


@router.get("/api/dashboard/categories")
def dashboard_categories(db: DbSession, user: CurrentUser, filters: Filters) -> list[dict]:
    return analytics.by_category(db, analytics.conditions(user, filters))


@router.get("/api/dashboard/timeline")
def dashboard_timeline(
    db: DbSession, user: CurrentUser, filters: Filters, granularity: analytics.Granularity = "day"
) -> list[dict]:
    return analytics.timeline(db, analytics.conditions(user, filters), granularity)


@router.get("/api/dashboard/confidence")
def dashboard_confidence(db: DbSession, user: CurrentUser, filters: Filters) -> list[dict]:
    return analytics.confidence_distribution(db, analytics.conditions(user, filters))


@router.get("/api/users", tags=["auth"])
def list_users(db: DbSession, _: AdminUser) -> list[dict]:
    """Minimal user list for the administrator's owner filter."""
    return [{"id": u.id, "name": u.name, "email": u.email} for u in db.scalars(select(User).order_by(User.name))]


def _report_query(
    user: User,
    filters: analytics.DashboardFilters,
    q: str | None,
    needs_review: bool | None,
):  # noqa: ANN202
    return build_list_query(
        user,
        q=q,
        category_id=filters.category_id,
        status=filters.status,
        date_from=filters.date_from,
        date_to=filters.date_to,
        owner_id=filters.owner_id,
        needs_review=needs_review,
    )


def _download(content: bytes, filename: str, media_type: str) -> Response:
    return Response(
        content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"', "Cache-Control": "no-store"},
    )


@router.get("/api/reports/excel", tags=["reports"])
def report_excel(
    db: DbSession,
    user: CurrentUser,
    filters: Filters,
    q: Annotated[str | None, Query(max_length=200)] = None,
    needs_review: bool | None = None,
) -> Response:
    content = reports.build_excel(db, user, _report_query(user, filters, q, needs_review), filters)
    log_activity(db, user_id=user.id, action=Action.EXPORT, detail="excel")
    stamp = datetime.now(UTC).strftime("%Y%m%d-%H%M")
    return _download(
        content,
        f"lexflow-reporte-{stamp}.xlsx",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


@router.get("/api/reports/csv", tags=["reports"])
def report_csv(
    db: DbSession,
    user: CurrentUser,
    filters: Filters,
    q: Annotated[str | None, Query(max_length=200)] = None,
    needs_review: bool | None = None,
) -> Response:
    content = reports.build_csv(db, _report_query(user, filters, q, needs_review))
    log_activity(db, user_id=user.id, action=Action.EXPORT, detail="csv")
    stamp = datetime.now(UTC).strftime("%Y%m%d-%H%M")
    return _download(content, f"lexflow-documentos-{stamp}.csv", "text/csv; charset=utf-8")
