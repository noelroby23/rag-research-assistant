from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_ingestion_service
from app.db.session import get_db
from app.schemas.documents import DocumentListResponse, DocumentResponse
from app.services.ingestion_service import (
    DocumentIngestionError,
    DocumentIngestionService,
    DocumentNotFoundError,
    DocumentValidationError,
)


router = APIRouter()


@router.get("", response_model=DocumentListResponse)
def list_documents(
    db: Session = Depends(get_db),
    ingestion_service: DocumentIngestionService = Depends(get_ingestion_service),
) -> DocumentListResponse:
    documents = ingestion_service.list_documents(db)
    return DocumentListResponse(documents=documents)


@router.get("/{document_id}", response_model=DocumentResponse)
def get_document(
    document_id: str,
    db: Session = Depends(get_db),
    ingestion_service: DocumentIngestionService = Depends(get_ingestion_service),
) -> DocumentResponse:
    try:
        return ingestion_service.get_document(db, document_id)
    except DocumentNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found") from exc



@router.post("/upload", response_model=DocumentResponse, status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    ingestion_service: DocumentIngestionService = Depends(get_ingestion_service),
) -> DocumentResponse:
    try:
        return await ingestion_service.ingest_upload(db, file)
    except DocumentValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except DocumentIngestionError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"document_id": exc.document_id, "message": exc.message},
        ) from exc


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(
    document_id: str,
    db: Session = Depends(get_db),
    ingestion_service: DocumentIngestionService = Depends(get_ingestion_service),
) -> None:
    try:
        ingestion_service.delete_document(db, document_id)
    except DocumentNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found") from exc
