from datetime import datetime

from app.schemas.common import ORMModel


class DocumentResponse(ORMModel):
    id: str
    filename: str
    original_name: str
    file_type: str
    mime_type: str | None
    file_size: int
    storage_path: str
    status: str
    error_message: str | None
    page_count: int | None
    created_at: datetime
    updated_at: datetime | None


class DocumentListResponse(ORMModel):
    documents: list[DocumentResponse]
