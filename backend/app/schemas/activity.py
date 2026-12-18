from datetime import datetime

from app.schemas.common import ORMModel


class ActivityOut(ORMModel):
    id: int
    user_id: int | None
    user_name: str | None = None
    action: str
    resource_type: str | None
    resource_id: int | None
    result: str
    detail: str | None
    created_at: datetime
