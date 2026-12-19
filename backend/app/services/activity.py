from sqlalchemy.orm import Session

from app.models import ActivityLog, ActivityResult


class Action:
    REGISTER = "user.register"
    LOGIN = "user.login"
    UPLOAD = "document.upload"
    UPDATE = "document.update"
    DELETE = "document.delete"
    PROCESS = "document.process"
    REPROCESS = "document.reprocess"
    CLASSIFY = "document.classify"
    CORRECT = "classification.correct"
    ENTITY_REVIEW = "entity.review"
    EXPORT = "report.export"


def log_activity(
    db: Session,
    *,
    user_id: int | None,
    action: str,
    result: ActivityResult = ActivityResult.SUCCESS,
    resource_type: str | None = None,
    resource_id: int | None = None,
    detail: str | None = None,
    commit: bool = True,
) -> None:
    """Record an audit event. Never pass credentials or document content as detail."""
    db.add(
        ActivityLog(
            user_id=user_id,
            action=action,
            result=result,
            resource_type=resource_type,
            resource_id=resource_id,
            detail=detail[:255] if detail else None,
        )
    )
    if commit:
        db.commit()
