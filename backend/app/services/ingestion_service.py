from pathlib import Path
from uuid import uuid4

from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.embeddings.base import EmbeddingService, EmbeddingServiceError
from app.models.document import Document, DocumentChunk, DocumentStatus
from app.parsers.base import DocumentParsingError
from app.parsers.parser_registry import ParserRegistry
from app.services.chunking import ChunkedSegment, ChunkingConfig, TextChunker
from app.vector_stores.base import VectorRecord, VectorStore, VectorStoreError


class DocumentValidationError(Exception):
    pass


class DocumentNotFoundError(Exception):
    pass


class DocumentIngestionError(Exception):
    def __init__(self, document_id: str, message: str) -> None:
        super().__init__(message)
        self.document_id = document_id
        self.message = message


class DocumentIngestionService:
    allowed_mime_types = {
        ".pdf": {"application/pdf", "application/octet-stream"},
        ".docx": {
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "application/octet-stream",
        },
        ".txt": {"text/plain", "application/octet-stream"},
        ".md": {"text/markdown", "text/plain", "application/octet-stream"},
    }

    def __init__(
        self,
        uploads_dir: Path | None = None,
        parser_registry: ParserRegistry | None = None,
        chunker: TextChunker | None = None,
        embedder: EmbeddingService | None = None,
        vector_store: VectorStore | None = None,
    ) -> None:
        self.uploads_dir = uploads_dir or settings.uploads_dir
        self.parser_registry = parser_registry or ParserRegistry()
        self.chunker = chunker or TextChunker(
            ChunkingConfig(chunk_size=settings.chunk_size, chunk_overlap=settings.chunk_overlap)
        )
        self.embedder = embedder
        self.vector_store = vector_store

    def list_documents(self, db: Session) -> list[Document]:
        return db.scalars(select(Document).order_by(Document.created_at.desc())).all()

    def get_document(self, db: Session, document_id: str) -> Document:
        document = db.get(Document, document_id)
        if document is None:
            raise DocumentNotFoundError("Document not found")
        return document

    async def ingest_upload(self, db: Session, file: UploadFile) -> Document:
        extension = self._validate_upload(file)
        self.uploads_dir.mkdir(parents=True, exist_ok=True)

        document_id = str(uuid4())
        stored_name = f"{document_id}{extension}"
        destination = self.uploads_dir / stored_name
        content = await file.read()
        destination.write_bytes(content)

        document = Document(
            id=document_id,
            filename=stored_name,
            original_name=file.filename or stored_name,
            file_type=extension.removeprefix("."),
            mime_type=file.content_type,
            file_size=len(content),
            storage_path=str(destination),
            status=DocumentStatus.UPLOADED,
        )
        db.add(document)
        db.commit()
        db.refresh(document)

        self._set_document_status(db, document, DocumentStatus.PROCESSING)

        try:
            parsed_document = self.parser_registry.get_parser(extension).parse(destination)
            chunks = self.chunker.chunk_document(parsed_document)
            if not chunks:
                raise DocumentParsingError("No text could be extracted from the uploaded document.")

            persisted_chunks = self._persist_chunks(db, document, chunks, parsed_document.page_count)
            embeddings = self._embed_chunks(persisted_chunks)
            self._index_chunks(document, persisted_chunks, embeddings)
            self._set_document_status(db, document, DocumentStatus.READY)
            return document
        except Exception as exc:
            db.rollback()
            self._safe_delete_vectors(document.id)
            self._set_document_status(db, document, DocumentStatus.FAILED, self._build_error_message(exc))
            raise DocumentIngestionError(document.id, document.error_message or "Failed to ingest document") from exc

    def delete_document(self, db: Session, document_id: str) -> None:
        document = self.get_document(db, document_id)
        if self.vector_store is None:
            raise VectorStoreError("A vector store is required to delete indexed document vectors.")

        self.vector_store.delete_document(document.id)

        storage_path = Path(document.storage_path)
        if storage_path.exists():
            storage_path.unlink()

        db.delete(document)
        db.commit()

    def _validate_upload(self, file: UploadFile) -> str:
        extension = Path(file.filename or "").suffix.lower()
        if extension not in self.allowed_mime_types:
            raise DocumentValidationError("Unsupported file type. Allowed: PDF, DOCX, TXT, MD.")

        if file.content_type:
            allowed_types = self.allowed_mime_types[extension]
            if file.content_type not in allowed_types:
                raise DocumentValidationError(
                    f"Invalid content type '{file.content_type}' for '{extension}' files."
                )

        return extension

    def _set_document_status(
        self,
        db: Session,
        document: Document,
        status: DocumentStatus,
        error_message: str | None = None,
    ) -> None:
        document.status = status
        document.error_message = error_message
        db.add(document)
        db.commit()
        db.refresh(document)

    def _persist_chunks(
        self,
        db: Session,
        document: Document,
        chunks: list[ChunkedSegment],
        page_count: int | None,
    ) -> list[DocumentChunk]:
        persisted_chunks = [
            DocumentChunk(
                id=str(uuid4()),
                document_id=document.id,
                chunk_index=chunk.chunk_index,
                text=chunk.text,
                token_count=chunk.token_count,
                character_count=chunk.character_count,
                page_number=chunk.page_number,
            )
            for chunk in chunks
        ]

        db.add_all(persisted_chunks)
        document.page_count = page_count
        db.add(document)
        db.commit()
        return persisted_chunks

    def _embed_chunks(self, chunks: list[DocumentChunk]) -> list[list[float]]:
        if self.embedder is None:
            raise EmbeddingServiceError("An embedding service is required to index document chunks.")

        embeddings = self.embedder.embed_texts([chunk.text for chunk in chunks])
        if len(embeddings) != len(chunks):
            raise EmbeddingServiceError("Embedding service returned an unexpected number of vectors.")
        return embeddings

    def _index_chunks(
        self,
        document: Document,
        chunks: list[DocumentChunk],
        embeddings: list[list[float]],
    ) -> None:
        if self.vector_store is None:
            raise VectorStoreError("A vector store is required to index document chunks.")

        records = [
            VectorRecord(
                id=chunk.id,
                vector=embedding,
                payload={
                    "chunk_id": chunk.id,
                    "document_id": document.id,
                    "filename": document.original_name,
                    "stored_filename": document.filename,
                    "page_number": chunk.page_number,
                    "chunk_index": chunk.chunk_index,
                    "text": chunk.text,
                },
            )
            for chunk, embedding in zip(chunks, embeddings)
        ]
        self.vector_store.upsert(records)

    def _safe_delete_vectors(self, document_id: str) -> None:
        if self.vector_store is None:
            return

        try:
            self.vector_store.delete_document(document_id)
        except Exception:
            return

    def _build_error_message(self, exc: Exception) -> str:
        message = str(exc).strip() or exc.__class__.__name__
        return message[:500]
