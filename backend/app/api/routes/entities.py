from fastapi import APIRouter, Response, status

from app.api.deps import CurrentUser, DbSession
from app.models import ExtractedEntity
from app.schemas.document import EntityCreate, EntityOut, EntityUpdate
from app.services import entities as service
from app.services.documents import get_document_for_user

router = APIRouter(tags=["entities"])


@router.get("/api/documents/{document_id}/entities", response_model=list[EntityOut])
def list_entities(
    document_id: int, db: DbSession, user: CurrentUser, include_dismissed: bool = False
) -> list[ExtractedEntity]:
    document = get_document_for_user(db, document_id, user)
    return service.list_entities(db, document, include_dismissed)


@router.post("/api/documents/{document_id}/entities", response_model=EntityOut, status_code=status.HTTP_201_CREATED)
def add_entity(document_id: int, data: EntityCreate, db: DbSession, user: CurrentUser) -> ExtractedEntity:
    document = get_document_for_user(db, document_id, user)
    return service.add_entity(
        db, document, user, entity_type=data.entity_type, value=data.value, page_number=data.page_number
    )


@router.patch("/api/entities/{entity_id}", response_model=EntityOut)
def update_entity(entity_id: int, data: EntityUpdate, db: DbSession, user: CurrentUser) -> ExtractedEntity:
    entity = service.get_entity_for_user(db, entity_id, user)
    return service.update_entity(
        db, entity, user, value=data.value, entity_type=data.entity_type, verified=data.verified
    )


@router.delete("/api/entities/{entity_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_entity(entity_id: int, db: DbSession, user: CurrentUser) -> Response:
    service.dismiss_entity(db, service.get_entity_for_user(db, entity_id, user), user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
