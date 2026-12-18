from datetime import date
from typing import Annotated, Literal
from urllib.parse import quote

from fastapi import APIRouter, File, Query, Response, UploadFile, status
from fastapi.responses import FileResponse

from app.api.deps import CurrentUser, DbSession
from app.core.config import get_settings
from app.core.errors import AppError
from app.models import Document, DocumentStatus
from app.schemas.common import Page
from app.schemas.document import (
    DocumentDetail,
    DocumentOut,
    DocumentUpdate,
    SortField,
    UploadResponse,
)
from app.services import documents as service
from app.services import pipeline, storage

router = APIRouter(prefix="/api/documents", tags=["documents"])


@router.get("", response_model=Page[DocumentOut])
def list_documents(
    db: DbSession,
    user: CurrentUser,
    q: Annotated[str | None, Query(max_length=200, description="Busca en título, nombre y contenido")] = None,
    category_id: int | None = None,
    status_filter: Annotated[DocumentStatus | None, Query(alias="status")] = None,
    date_from: date | None = None,
    date_to: date | None = None,
    owner_id: Annotated[int | None, Query(description="Solo administradores")] = None,
    needs_review: bool | None = None,
    sort: SortField = "created_at",
    order: Literal["asc", "desc"] = "desc",
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> Page[DocumentOut]:
    stmt = service.build_list_query(
        user,
        q=q,
        category_id=category_id,
        status=status_filter,
        date_from=date_from,
        date_to=date_to,
        owner_id=owner_id,
        needs_review=needs_review,
    )
    items, total = service.list_documents(db, stmt, sort=sort, order=order, page=page, page_size=page_size)
    return Page(
        items=[DocumentOut.model_validate(d) for d in items], total=total, page=page, page_size=page_size
    )


@router.post("", response_model=UploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_documents(
    db: DbSession,
    user: CurrentUser,
    files: Annotated[list[UploadFile], File(description="Uno o varios archivos PDF")],
) -> UploadResponse:
    limit = get_settings().max_files_per_upload
    if len(files) > limit:
        raise AppError(422, "too_many_files", f"Puedes subir como máximo {limit} archivos a la vez")

    results = []
    for upload in files:
        result, document_id = await service.store_upload(db, user, upload)
        results.append(result)
        if document_id is not None:
            pipeline.enqueue(document_id)

    return UploadResponse(
        results=results,
        created=sum(r.status == "created" for r in results),
        duplicates=sum(r.status == "duplicate" for r in results),
        rejected=sum(r.status == "rejected" for r in results),
    )


@router.get("/{document_id}", response_model=DocumentDetail)
def get_document(document_id: int, db: DbSession, user: CurrentUser) -> Document:
    return service.get_document_for_user(db, document_id, user, detail=True)


@router.patch("/{document_id}", response_model=DocumentOut)
def update_document(document_id: int, data: DocumentUpdate, db: DbSession, user: CurrentUser) -> Document:
    document = service.get_document_for_user(db, document_id, user)
    return service.update_document(db, document, data, user)


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(document_id: int, db: DbSession, user: CurrentUser) -> Response:
    document = service.get_document_for_user(db, document_id, user)
    service.delete_document(db, document, user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def _file_response(document: Document, disposition: str) -> FileResponse:
    path = storage.resolve(document.file_path)
    if not path.is_file():
        raise AppError(404, "file_missing", "El archivo ya no está disponible en el almacenamiento")
    return FileResponse(
        path,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f"{disposition}; filename*=UTF-8''{quote(document.filename)}",
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store",
        },
    )


@router.get("/{document_id}/download", response_class=FileResponse)
def download_document(document_id: int, db: DbSession, user: CurrentUser) -> FileResponse:
    return _file_response(service.get_document_for_user(db, document_id, user), "attachment")


@router.get("/{document_id}/file", response_class=FileResponse)
def view_document(document_id: int, db: DbSession, user: CurrentUser) -> FileResponse:
    """Same file served inline, for the in-app PDF viewer."""
    return _file_response(service.get_document_for_user(db, document_id, user), "inline")


@router.post("/{document_id}/process", response_model=DocumentOut, status_code=status.HTTP_202_ACCEPTED)
def reprocess_document(document_id: int, db: DbSession, user: CurrentUser) -> Document:
    document = service.get_document_for_user(db, document_id, user)
    service.mark_for_reprocessing(db, document, user)
    pipeline.enqueue(document.id)
    db.refresh(document)
    return document
