from datetime import datetime
from typing import Literal

from app.ml.entities import EntityType

from pydantic import BaseModel, Field, field_validator

from app.schemas.common import ORMModel


class CategoryOut(ORMModel):
    id: int
    slug: str
    name: str
    description: str | None


class TopPrediction(BaseModel):
    slug: str
    confidence: float


class ClassificationOut(ORMModel):
    id: int
    category: CategoryOut | None
    confidence: float | None
    top_predictions: list[TopPrediction] | None
    model_version: str
    manually_corrected: bool
    created_at: datetime


class ClassificationCorrection(BaseModel):
    category_id: int


class OwnerOut(ORMModel):
    id: int
    name: str


class DocumentOut(ORMModel):
    id: int
    title: str
    filename: str
    description: str | None
    file_size: int
    file_hash: str
    page_count: int | None
    status: str
    is_scanned: bool
    needs_review: bool
    error_message: str | None
    category: CategoryOut | None
    classification: ClassificationOut | None
    owner: OwnerOut
    created_at: datetime
    updated_at: datetime
    processed_at: datetime | None


class PageOut(ORMModel):
    page_number: int
    text: str
    char_count: int
    needs_ocr: bool


class JobOut(ORMModel):
    id: int
    status: str
    attempts: int
    error_message: str | None
    started_at: datetime | None
    completed_at: datetime | None
    duration_ms: int | None


class DocumentDetail(DocumentOut):
    pages: list[PageOut]
    jobs: list[JobOut]
    classifications: list[ClassificationOut]


class DocumentUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=2000)

    @field_validator("title")
    @classmethod
    def strip_title(cls, value: str | None) -> str | None:
        return value.strip() if value else value


class UploadItemResult(BaseModel):
    filename: str
    status: Literal["created", "duplicate", "rejected"]
    message: str
    document: DocumentOut | None = None


class UploadResponse(BaseModel):
    results: list[UploadItemResult]
    created: int
    duplicates: int
    rejected: int


SortField = Literal["created_at", "title", "file_size", "status", "page_count"]


EntityTypeName = Literal["person", "organization", "date", "amount", "case_number", "email", "reference"]
assert set(EntityTypeName.__args__) == set(EntityType.ALL)


class EntityOut(ORMModel):
    id: int
    document_id: int
    entity_type: str
    value: str
    normalized_value: str
    page_number: int | None
    occurrences: int
    source: str
    verified: bool


class EntityCreate(BaseModel):
    entity_type: EntityTypeName
    value: str = Field(min_length=1, max_length=500)
    page_number: int | None = Field(default=None, ge=1)


class EntityUpdate(BaseModel):
    entity_type: EntityTypeName | None = None
    value: str | None = Field(default=None, min_length=1, max_length=500)
    verified: bool | None = None