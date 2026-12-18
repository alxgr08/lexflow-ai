from typing import Annotated

from fastapi import APIRouter, Query
from sqlalchemy import func, select, text

from app.api.deps import CurrentUser, DbSession
from app.core.config import get_settings
from app.models import ActivityLog, Category, User
from app.schemas.activity import ActivityOut
from app.schemas.common import Page
from app.schemas.document import CategoryOut

router = APIRouter(prefix="/api", tags=["system"])


@router.get("/health")
def health(db: DbSession) -> dict:
    try:
        db.execute(text("SELECT 1"))
        database = "ok"
    except Exception:
        database = "unavailable"
    return {
        "status": "ok" if database == "ok" else "degraded",
        "app": get_settings().app_name,
        "database": database,
    }


@router.get("/categories", response_model=list[CategoryOut], tags=["documents"])
def list_categories(db: DbSession, _: CurrentUser) -> list[Category]:
    return list(db.scalars(select(Category).order_by(Category.id)).all())


@router.get("/activity", response_model=Page[ActivityOut])
def list_activity(
    db: DbSession,
    user: CurrentUser,
    action: Annotated[str | None, Query(max_length=50)] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> Page[ActivityOut]:
    """Users see their own events; administrators see everyone's."""
    stmt = select(ActivityLog, User.name).outerjoin(User, User.id == ActivityLog.user_id)
    if not user.is_admin:
        stmt = stmt.where(ActivityLog.user_id == user.id)
    if action:
        stmt = stmt.where(ActivityLog.action == action)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.execute(
        stmt.order_by(ActivityLog.id.desc()).offset((page - 1) * page_size).limit(page_size)
    ).all()
    items = [
        ActivityOut.model_validate(log).model_copy(update={"user_name": name}) for log, name in rows
    ]
    return Page(items=items, total=total, page=page, page_size=page_size)
