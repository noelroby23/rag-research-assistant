import io
import math
import re
from datetime import datetime, timezone
from pathlib import Path

import pytest
from fastapi import UploadFile
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from starlette.datastructures import Headers

from app.api.dependencies import get_chat_service
from app.db.session import get_db
from app.db.base import Base
from app.embeddings.base import EmbeddingService
from app.llm.base import LLMService
from app.main import app
from app.models.chat import ChatMessage, ChatRole, ChatSession
from app.models.document import Document
from app.services.answer_service import AnswerService
from app.services.chat_service import (
    ChatProviderError,
    ChatQueryError,
    ChatQueryResult,
    NOT_ENOUGH_INFORMATION_ANSWER,
    ChatService,
)
from app.services.chunking import ChunkingConfig, TextChunker
from app.services.ingestion_service import DocumentIngestionService
from app.services.prompt_builder import PromptBuilder
from app.services.retrieval_service import RetrievalService
from app.vector_stores.base import VectorRecord, VectorSearchResult, VectorStore


class HashEmbeddingService(EmbeddingService):
    def __init__(self, dimensions: int = 32) -> None:
        self.dimensions = dimensions

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        return [self._embed_text(text) for text in texts]

    def _embed_text(self, text: str) -> list[float]:
        vector = [0.0] * self.dimensions
        for token in re.findall(r"\w+", text.lower()):
            index = sum(ord(char) for char in token) % self.dimensions
            vector[index] += 1.0
        return vector


class InMemoryVectorStore(VectorStore):
    def __init__(self) -> None:
        self.records: list[VectorRecord] = []
        self.deleted_document_ids: list[str] = []

    def upsert(self, records: list[VectorRecord]) -> None:
        self.records.extend(records)

    def search(
        self,
        query_vector: list[float],
        top_k: int,
        document_ids: list[str] | None = None,
    ) -> list[VectorSearchResult]:
        allowed_document_ids = set(document_ids or [])
        scored_results: list[VectorSearchResult] = []

        for record in self.records:
            if allowed_document_ids and record.payload.get("document_id") not in allowed_document_ids:
                continue

            score = self._cosine_similarity(query_vector, record.vector)
            scored_results.append(
                VectorSearchResult(
                    id=record.id,
                    score=score,
                    payload=record.payload,
                )
            )

        scored_results.sort(key=lambda result: result.score, reverse=True)
        return scored_results[:top_k]

    def delete_document(self, document_id: str) -> None:
        self.deleted_document_ids.append(document_id)
        self.records = [record for record in self.records if record.payload.get("document_id") != document_id]

    def _cosine_similarity(self, first: list[float], second: list[float]) -> float:
        numerator = sum(left * right for left, right in zip(first, second))
        first_norm = math.sqrt(sum(value * value for value in first))
        second_norm = math.sqrt(sum(value * value for value in second))
        if first_norm == 0 or second_norm == 0:
            return 0.0
        return numerator / (first_norm * second_norm)


class RecordingLLMService(LLMService):
    def __init__(self, answer: str = "The backend uses FastAPI. [S1]") -> None:
        self.answer = answer
        self.calls = 0
        self.system_prompts: list[str] = []
        self.user_prompts: list[str] = []

    def generate_answer(self, system_prompt: str, user_prompt: str) -> str:
        self.calls += 1
        self.system_prompts.append(system_prompt)
        self.user_prompts.append(user_prompt)
        return self.answer


class FailingLLMService(LLMService):
    def generate_answer(self, system_prompt: str, user_prompt: str) -> str:
        raise RuntimeError("LLM provider failed")


@pytest.fixture
def db_session(tmp_path: Path):
    engine = create_engine(f"sqlite:///{tmp_path / 'test_query.db'}", connect_args={"check_same_thread": False})
    TestingSessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False, class_=Session)
    Base.metadata.create_all(bind=engine)

    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def build_upload_file(filename: str, content: str, content_type: str = "text/plain") -> UploadFile:
    return UploadFile(
        filename=filename,
        file=io.BytesIO(content.encode("utf-8")),
        headers=Headers({"content-type": content_type}),
    )


def build_chat_service(
    embedder: EmbeddingService,
    vector_store: VectorStore,
    llm_service: LLMService,
    min_score: float = 0.3,
) -> ChatService:
    return ChatService(
        embedder=embedder,
        retrieval_service=RetrievalService(vector_store=vector_store, min_score=min_score),
        answer_service=AnswerService(llm_service=llm_service, prompt_builder=PromptBuilder()),
    )


def create_session(db: Session, title: str = "Research Chat") -> ChatSession:
    session = ChatSession(id="session-1", title=title)
    db.add(session)
    db.commit()
    db.refresh(session)
    return session


async def ingest_text_document(
    db: Session,
    tmp_path: Path,
    embedder: EmbeddingService,
    vector_store: VectorStore,
    filename: str,
    content: str,
    chunk_size: int = 120,
) -> Document:
    ingestion_service = DocumentIngestionService(
        uploads_dir=tmp_path / "uploads",
        chunker=TextChunker(ChunkingConfig(chunk_size=chunk_size, chunk_overlap=20)),
        embedder=embedder,
        vector_store=vector_store,
    )
    return await ingestion_service.ingest_upload(db, build_upload_file(filename, content))


@pytest.mark.anyio
async def test_successful_query_flow_after_ingestion_and_indexing(db_session: Session, tmp_path: Path) -> None:
    embedder = HashEmbeddingService()
    vector_store = InMemoryVectorStore()
    llm_service = RecordingLLMService("The backend uses FastAPI and stores metadata in SQLite. [S1]")
    document = await ingest_text_document(
        db=db_session,
        tmp_path=tmp_path,
        embedder=embedder,
        vector_store=vector_store,
        filename="backend_notes.txt",
        content="The backend uses FastAPI for APIs and SQLite for metadata storage.",
    )
    session = create_session(db_session)
    chat_service = build_chat_service(embedder, vector_store, llm_service)

    result = chat_service.query(
        db=db_session,
        session_id=session.id,
        question="What does the backend use for APIs?",
    )

    assert result.answer == "The backend uses FastAPI and stores metadata in SQLite. [S1]"
    assert result.retrieved_count == 1
    assert len(result.supporting_chunks) == 1
    assert result.supporting_chunks[0]["document_id"] == document.id
    assert result.citations[0]["filename"] == "backend_notes.txt"
    assert llm_service.calls == 1
    assert "[S1] backend_notes.txt" in llm_service.user_prompts[0]


@pytest.mark.anyio
async def test_citations_include_only_referenced_source_labels(db_session: Session, tmp_path: Path) -> None:
    embedder = HashEmbeddingService()
    vector_store = InMemoryVectorStore()
    llm_service = RecordingLLMService("FastAPI is used for APIs [S2].")
    await ingest_text_document(
        db=db_session,
        tmp_path=tmp_path,
        embedder=embedder,
        vector_store=vector_store,
        filename="chunked.txt",
        content=(
            "FastAPI powers the first part of the backend. "
            "The backend also uses FastAPI in document routes and chat routes."
        ),
        chunk_size=35,
    )
    session = create_session(db_session, title="Citation Filter Chat")
    chat_service = build_chat_service(embedder, vector_store, llm_service)

    result = chat_service.query(
        db=db_session,
        session_id=session.id,
        question="Where is FastAPI used?",
        top_k=2,
    )

    assert result.retrieved_count == 2
    assert len(result.supporting_chunks) == 2
    assert len(result.citations) == 1
    assert result.citations[0]["chunk_id"] == result.supporting_chunks[1]["chunk_id"]


@pytest.mark.anyio
async def test_document_id_filtering_during_query(db_session: Session, tmp_path: Path) -> None:
    embedder = HashEmbeddingService()
    vector_store = InMemoryVectorStore()
    llm_service = RecordingLLMService("React powers the frontend UI. [S1]")
    backend_doc = await ingest_text_document(
        db=db_session,
        tmp_path=tmp_path,
        embedder=embedder,
        vector_store=vector_store,
        filename="backend.txt",
        content="FastAPI powers the backend services.",
    )
    frontend_doc = await ingest_text_document(
        db=db_session,
        tmp_path=tmp_path,
        embedder=embedder,
        vector_store=vector_store,
        filename="frontend.txt",
        content="React powers the frontend interface for the research assistant.",
    )
    session = create_session(db_session, title="Filtered Chat")
    chat_service = build_chat_service(embedder, vector_store, llm_service)

    result = chat_service.query(
        db=db_session,
        session_id=session.id,
        question="What powers the frontend interface?",
        document_ids=[frontend_doc.id],
    )

    assert result.retrieved_count == 1
    assert all(citation["document_id"] == frontend_doc.id for citation in result.citations)
    assert all(chunk["document_id"] == frontend_doc.id for chunk in result.supporting_chunks)
    assert all(citation["document_id"] != backend_doc.id for citation in result.citations)


@pytest.mark.anyio
async def test_insufficient_evidence_returns_grounded_fallback(db_session: Session, tmp_path: Path) -> None:
    embedder = HashEmbeddingService()
    vector_store = InMemoryVectorStore()
    llm_service = RecordingLLMService("This should not be used")
    await ingest_text_document(
        db=db_session,
        tmp_path=tmp_path,
        embedder=embedder,
        vector_store=vector_store,
        filename="stack.txt",
        content="The system uses FastAPI, React, Qdrant, and SQLite.",
    )
    session = create_session(db_session, title="Fallback Chat")
    chat_service = build_chat_service(embedder, vector_store, llm_service, min_score=0.95)

    result = chat_service.query(
        db=db_session,
        session_id=session.id,
        question="What is the capital of France?",
    )

    assert result.answer == NOT_ENOUGH_INFORMATION_ANSWER
    assert result.retrieved_count == 0
    assert result.citations == []
    assert result.supporting_chunks == []
    assert llm_service.calls == 0


@pytest.mark.anyio
async def test_query_provider_failure_keeps_chat_history_consistent(db_session: Session, tmp_path: Path) -> None:
    embedder = HashEmbeddingService()
    vector_store = InMemoryVectorStore()
    await ingest_text_document(
        db=db_session,
        tmp_path=tmp_path,
        embedder=embedder,
        vector_store=vector_store,
        filename="failure.txt",
        content="FastAPI is used in the backend service layer.",
    )
    session = create_session(db_session, title="Provider Failure Chat")
    chat_service = build_chat_service(embedder, vector_store, FailingLLMService())

    with pytest.raises(ChatProviderError):
        chat_service.query(
            db=db_session,
            session_id=session.id,
            question="Which framework is used?",
        )

    messages = db_session.scalars(
        select(ChatMessage).where(ChatMessage.session_id == session.id).order_by(ChatMessage.created_at)
    ).all()
    assert messages == []


@pytest.mark.anyio
async def test_retrieval_payload_validation_failure_path(db_session: Session, tmp_path: Path) -> None:
    embedder = HashEmbeddingService()
    vector_store = InMemoryVectorStore()
    llm_service = RecordingLLMService()
    session = create_session(db_session, title="Payload Validation Chat")

    vector_store.records.append(
        VectorRecord(
            id="broken-record",
            vector=embedder.embed_texts(["FastAPI backend"])[0],
            payload={
                "document_id": "doc-1",
                "filename": "broken.txt",
                "chunk_index": 0,
                "text": "Broken payload missing chunk_id",
            },
        )
    )

    chat_service = build_chat_service(embedder, vector_store, llm_service)

    with pytest.raises(ChatQueryError) as exc_info:
        chat_service.query(
            db=db_session,
            session_id=session.id,
            question="FastAPI backend",
        )

    assert "missing required fields" in str(exc_info.value)
    messages = db_session.scalars(select(ChatMessage).where(ChatMessage.session_id == session.id)).all()
    assert messages == []


@pytest.mark.anyio
async def test_chat_history_persistence_for_user_and_assistant(db_session: Session, tmp_path: Path) -> None:
    embedder = HashEmbeddingService()
    vector_store = InMemoryVectorStore()
    llm_service = RecordingLLMService("FastAPI is used. [S1]")
    await ingest_text_document(
        db=db_session,
        tmp_path=tmp_path,
        embedder=embedder,
        vector_store=vector_store,
        filename="history.txt",
        content="FastAPI is used in the backend service layer.",
    )
    session = create_session(db_session, title="History Chat")
    chat_service = build_chat_service(embedder, vector_store, llm_service)

    result = chat_service.query(
        db=db_session,
        session_id=session.id,
        question="Which framework is used?",
    )

    messages = db_session.scalars(
        select(ChatMessage).where(ChatMessage.session_id == session.id).order_by(ChatMessage.created_at)
    ).all()

    assert len(messages) == 2
    assert messages[0].role == ChatRole.USER
    assert messages[0].content == "Which framework is used?"
    assert messages[1].role == ChatRole.ASSISTANT
    assert messages[1].content == result.answer


@pytest.mark.anyio
async def test_citation_structure_in_response(db_session: Session, tmp_path: Path) -> None:
    embedder = HashEmbeddingService()
    vector_store = InMemoryVectorStore()
    llm_service = RecordingLLMService("SQLite stores metadata. [S1]")
    document = await ingest_text_document(
        db=db_session,
        tmp_path=tmp_path,
        embedder=embedder,
        vector_store=vector_store,
        filename="metadata.txt",
        content="SQLite stores metadata for uploaded documents and sessions.",
    )
    session = create_session(db_session, title="Citation Chat")
    chat_service = build_chat_service(embedder, vector_store, llm_service)

    result = chat_service.query(
        db=db_session,
        session_id=session.id,
        question="What stores metadata?",
    )

    citation = result.citations[0]
    supporting_chunk = result.supporting_chunks[0]

    assert citation["filename"] == "metadata.txt"
    assert citation["document_id"] == document.id
    assert citation["chunk_id"] == supporting_chunk["chunk_id"]
    assert isinstance(citation["chunk_index"], int)
    assert "text" in supporting_chunk
    assert isinstance(supporting_chunk["score"], float)


@pytest.mark.anyio
async def test_top_k_limits_retrieved_chunks(db_session: Session, tmp_path: Path) -> None:
    embedder = HashEmbeddingService()
    vector_store = InMemoryVectorStore()
    llm_service = RecordingLLMService("FastAPI appears in the retrieved sources. [S1]")
    await ingest_text_document(
        db=db_session,
        tmp_path=tmp_path,
        embedder=embedder,
        vector_store=vector_store,
        filename="multi_chunk.txt",
        content=(
            "FastAPI handles API routing for the system. "
            "FastAPI also works with document uploads and query endpoints. "
            "FastAPI is mentioned repeatedly so multiple chunks stay relevant."
        ),
        chunk_size=45,
    )
    session = create_session(db_session, title="Top K Chat")
    chat_service = build_chat_service(embedder, vector_store, llm_service)

    result = chat_service.query(
        db=db_session,
        session_id=session.id,
        question="Where is FastAPI used?",
        top_k=1,
    )

    assert result.retrieved_count == 1
    assert len(result.citations) == 1
    assert len(result.supporting_chunks) == 1


def test_post_chat_query_route_response_shape() -> None:
    class StubChatService:
        def query(self, db, session_id: str, question: str, document_ids: list[str] | None = None, top_k: int | None = None):
            message = ChatMessage(
                id="assistant-message-1",
                session_id=session_id,
                role=ChatRole.ASSISTANT,
                content="Grounded answer [S1]",
                created_at=datetime.now(timezone.utc),
            )
            return ChatQueryResult(
                answer="Grounded answer [S1]",
                citations=[
                    {
                        "filename": "paper.txt",
                        "chunk_id": "chunk-1",
                        "document_id": "doc-1",
                        "page_number": 2,
                        "chunk_index": 0,
                    }
                ],
                supporting_chunks=[
                    {
                        "source_label": "S1",
                        "filename": "paper.txt",
                        "chunk_id": "chunk-1",
                        "document_id": "doc-1",
                        "page_number": 2,
                        "chunk_index": 0,
                        "score": 0.91,
                        "text": "Evidence text",
                    }
                ],
                retrieved_count=1,
                message=message,
            )

    def override_chat_service() -> StubChatService:
        return StubChatService()

    def override_db():
        yield object()

    app.dependency_overrides[get_chat_service] = override_chat_service
    app.dependency_overrides[get_db] = override_db

    try:
        client = TestClient(app)
        response = client.post(
            "/api/chat/query",
            json={
                "session_id": "session-1",
                "question": "What does the paper say?",
                "document_ids": ["doc-1"],
                "top_k": 3,
            },
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    body = response.json()
    assert body["answer"] == "Grounded answer [S1]"
    assert body["retrieved_count"] == 1
    assert body["citations"][0]["filename"] == "paper.txt"
    assert body["supporting_chunks"][0]["source_label"] == "S1"
    assert body["message"]["role"] == "assistant"
