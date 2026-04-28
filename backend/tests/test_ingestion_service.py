import io
from pathlib import Path

import pytest
from fastapi import UploadFile
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from starlette.datastructures import Headers

from app.db.base import Base
from app.models.document import Document, DocumentChunk, DocumentStatus
from app.parsers.base import BaseParser, DocumentParsingError, ParsedDocument
from app.parsers.parser_registry import ParserRegistry
from app.services.chunking import ChunkingConfig, TextChunker
from app.services.ingestion_service import DocumentIngestionError, DocumentIngestionService
from app.embeddings.base import EmbeddingService, EmbeddingServiceError
from app.vector_stores.base import VectorRecord, VectorSearchResult, VectorStore, VectorStoreError


class FailingParser(BaseParser):
    def parse(self, file_path: Path) -> ParsedDocument:
        raise DocumentParsingError("Parser exploded on purpose")


class FakeEmbeddingService(EmbeddingService):
    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        return [[float(index + 1), float(len(text))] for index, text in enumerate(texts)]


class FailingEmbeddingService(EmbeddingService):
    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        raise EmbeddingServiceError("Embedding provider is unavailable")


class RecordingVectorStore(VectorStore):
    def __init__(self, fail_on_upsert: bool = False) -> None:
        self.fail_on_upsert = fail_on_upsert
        self.records: list[VectorRecord] = []
        self.deleted_document_ids: list[str] = []

    def upsert(self, records: list[VectorRecord]) -> None:
        if self.fail_on_upsert:
            raise VectorStoreError("Qdrant indexing failed")
        self.records.extend(records)

    def search(
        self,
        query_vector: list[float],
        top_k: int,
        document_ids: list[str] | None = None,
    ) -> list[VectorSearchResult]:
        return []

    def delete_document(self, document_id: str) -> None:
        self.deleted_document_ids.append(document_id)
        self.records = [record for record in self.records if record.payload.get("document_id") != document_id]


class TrackingService(DocumentIngestionService):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.status_history: list[DocumentStatus] = []

    def _set_document_status(
        self,
        db: Session,
        document: Document,
        status: DocumentStatus,
        error_message: str | None = None,
    ) -> None:
        self.status_history.append(status)
        super()._set_document_status(db, document, status, error_message)


@pytest.fixture
def db_session(tmp_path: Path):
    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}", connect_args={"check_same_thread": False})
    TestingSessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False, class_=Session)
    Base.metadata.create_all(bind=engine)

    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def build_upload_file(filename: str, content: str, content_type: str) -> UploadFile:
    return UploadFile(
        filename=filename,
        file=io.BytesIO(content.encode("utf-8")),
        headers=Headers({"content-type": content_type}),
    )


def build_tracking_service(tmp_path: Path, vector_store: VectorStore | None = None, embedder: EmbeddingService | None = None):
    return TrackingService(
        uploads_dir=tmp_path / "uploads",
        chunker=TextChunker(ChunkingConfig(chunk_size=40, chunk_overlap=10)),
        embedder=embedder or FakeEmbeddingService(),
        vector_store=vector_store or RecordingVectorStore(),
    )


@pytest.mark.anyio
async def test_successful_upload_and_ingestion_indexes_vectors(db_session: Session, tmp_path: Path) -> None:
    vector_store = RecordingVectorStore()
    service = TrackingService(
        uploads_dir=tmp_path / "uploads",
        chunker=TextChunker(ChunkingConfig(chunk_size=40, chunk_overlap=10)),
        embedder=FakeEmbeddingService(),
        vector_store=vector_store,
    )
    upload = build_upload_file(
        "notes.txt",
        "This is the first sentence. This is the second sentence. This is the third sentence.",
        "text/plain",
    )

    document = await service.ingest_upload(db_session, upload)

    stored_document = db_session.get(Document, document.id)
    chunks = db_session.scalars(
        select(DocumentChunk).where(DocumentChunk.document_id == document.id).order_by(DocumentChunk.chunk_index)
    ).all()

    assert stored_document is not None
    assert stored_document.status == DocumentStatus.READY
    assert stored_document.error_message is None
    assert Path(stored_document.storage_path).exists()
    assert service.status_history == [DocumentStatus.PROCESSING, DocumentStatus.READY]
    assert len(chunks) >= 2
    assert len(vector_store.records) == len(chunks)

    first_record = vector_store.records[0]
    assert first_record.id == chunks[0].id
    assert first_record.payload["chunk_id"] == chunks[0].id
    assert first_record.payload["document_id"] == document.id
    assert first_record.payload["filename"] == "notes.txt"
    assert first_record.payload["chunk_index"] == chunks[0].chunk_index
    assert first_record.payload["text"] == chunks[0].text


@pytest.mark.anyio
async def test_chunk_metadata_persistence(db_session: Session, tmp_path: Path) -> None:
    service = DocumentIngestionService(
        uploads_dir=tmp_path / "uploads",
        chunker=TextChunker(ChunkingConfig(chunk_size=25, chunk_overlap=5)),
        embedder=FakeEmbeddingService(),
        vector_store=RecordingVectorStore(),
    )
    upload = build_upload_file(
        "paper.txt",
        "Alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu.",
        "text/plain",
    )

    document = await service.ingest_upload(db_session, upload)
    chunks = db_session.scalars(
        select(DocumentChunk).where(DocumentChunk.document_id == document.id).order_by(DocumentChunk.chunk_index)
    ).all()

    assert len(chunks) >= 2
    assert chunks[0].document_id == document.id
    assert chunks[0].chunk_index == 0
    assert chunks[0].page_number is None
    assert chunks[0].text
    assert chunks[0].character_count == len(chunks[0].text)
    assert chunks[0].token_count is not None


@pytest.mark.anyio
async def test_document_status_transitions(db_session: Session, tmp_path: Path) -> None:
    service = build_tracking_service(tmp_path)
    upload = build_upload_file(
        "status.txt",
        "One two three four five six seven eight nine ten eleven twelve.",
        "text/plain",
    )

    document = await service.ingest_upload(db_session, upload)
    refreshed = db_session.get(Document, document.id)

    assert refreshed is not None
    assert refreshed.status == DocumentStatus.READY
    assert service.status_history == [DocumentStatus.PROCESSING, DocumentStatus.READY]


@pytest.mark.anyio
async def test_parser_failure_marks_document_as_failed(db_session: Session, tmp_path: Path) -> None:
    registry = ParserRegistry()
    registry._parsers[".txt"] = FailingParser()
    vector_store = RecordingVectorStore()
    service = TrackingService(
        uploads_dir=tmp_path / "uploads",
        parser_registry=registry,
        embedder=FakeEmbeddingService(),
        vector_store=vector_store,
    )
    upload = build_upload_file("broken.txt", "This will fail.", "text/plain")

    with pytest.raises(DocumentIngestionError):
        await service.ingest_upload(db_session, upload)

    document = db_session.scalars(select(Document).order_by(Document.created_at.desc())).first()
    assert document is not None
    assert document.status == DocumentStatus.FAILED
    assert document.error_message == "Parser exploded on purpose"
    assert service.status_history == [DocumentStatus.PROCESSING, DocumentStatus.FAILED]
    assert vector_store.deleted_document_ids == [document.id]


@pytest.mark.anyio
async def test_embedding_failure_marks_document_as_failed(db_session: Session, tmp_path: Path) -> None:
    vector_store = RecordingVectorStore()
    service = TrackingService(
        uploads_dir=tmp_path / "uploads",
        embedder=FailingEmbeddingService(),
        vector_store=vector_store,
    )
    upload = build_upload_file("embeddings.txt", "Embedding failure should fail ingestion.", "text/plain")

    with pytest.raises(DocumentIngestionError):
        await service.ingest_upload(db_session, upload)

    document = db_session.scalars(select(Document).order_by(Document.created_at.desc())).first()
    assert document is not None
    assert document.status == DocumentStatus.FAILED
    assert document.error_message == "Embedding provider is unavailable"
    assert service.status_history == [DocumentStatus.PROCESSING, DocumentStatus.FAILED]
    assert vector_store.deleted_document_ids == [document.id]
    assert vector_store.records == []


@pytest.mark.anyio
async def test_indexing_failure_marks_document_as_failed(db_session: Session, tmp_path: Path) -> None:
    vector_store = RecordingVectorStore(fail_on_upsert=True)
    service = TrackingService(
        uploads_dir=tmp_path / "uploads",
        embedder=FakeEmbeddingService(),
        vector_store=vector_store,
    )
    upload = build_upload_file("indexing.txt", "Indexing failure should fail ingestion cleanly.", "text/plain")

    with pytest.raises(DocumentIngestionError):
        await service.ingest_upload(db_session, upload)

    document = db_session.scalars(select(Document).order_by(Document.created_at.desc())).first()
    assert document is not None
    assert document.status == DocumentStatus.FAILED
    assert document.error_message == "Qdrant indexing failed"
    assert service.status_history == [DocumentStatus.PROCESSING, DocumentStatus.FAILED]
    assert vector_store.deleted_document_ids == [document.id]


@pytest.mark.anyio
async def test_delete_removes_document_chunks_and_file(db_session: Session, tmp_path: Path) -> None:
    vector_store = RecordingVectorStore()
    service = DocumentIngestionService(
        uploads_dir=tmp_path / "uploads",
        chunker=TextChunker(ChunkingConfig(chunk_size=20, chunk_overlap=5)),
        embedder=FakeEmbeddingService(),
        vector_store=vector_store,
    )
    upload = build_upload_file(
        "delete_me.txt",
        "Delete path should remove document rows and chunk rows too.",
        "text/plain",
    )

    document = await service.ingest_upload(db_session, upload)
    storage_path = Path(document.storage_path)

    assert storage_path.exists()
    assert db_session.scalar(select(DocumentChunk).where(DocumentChunk.document_id == document.id)) is not None

    service.delete_document(db_session, document.id)

    assert not storage_path.exists()
    assert db_session.get(Document, document.id) is None
    assert db_session.scalar(select(DocumentChunk).where(DocumentChunk.document_id == document.id)) is None
    assert vector_store.deleted_document_ids == [document.id]
