from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from app.api.dependencies import get_chat_service
from app.db.base import Base
from app.db.session import get_db
from app.embeddings.base import EmbeddingService
from app.llm.base import LLMService
from app.main import app
from app.models.chat import ChatMessage, ChatRole, ChatSession
from app.services.answer_service import AnswerService
from app.services.chat_service import ChatService
from app.services.prompt_builder import PromptBuilder
from app.services.retrieval_service import RetrievalService
from app.vector_stores.base import VectorRecord, VectorSearchResult, VectorStore


class FastAPIEmbeddingService(EmbeddingService):
    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        embeddings: list[list[float]] = []
        for text in texts:
            if "fastapi" in text.lower():
                embeddings.append([1.0, 0.0])
            else:
                embeddings.append([0.0, 1.0])
        return embeddings


class StaticLLMService(LLMService):
    def generate_answer(self, system_prompt: str, user_prompt: str) -> str:
        return "FastAPI is used in the backend. [S1]"


class MemoryVectorStore(VectorStore):
    def __init__(self) -> None:
        self.records: list[VectorRecord] = []

    def upsert(self, records: list[VectorRecord]) -> None:
        self.records.extend(records)

    def search(
        self,
        query_vector: list[float],
        top_k: int,
        document_ids: list[str] | None = None,
    ) -> list[VectorSearchResult]:
        allowed_document_ids = set(document_ids or [])
        results: list[VectorSearchResult] = []

        for record in self.records:
            if allowed_document_ids and record.payload.get("document_id") not in allowed_document_ids:
                continue

            score = 0.95 if record.vector == query_vector else 0.05
            results.append(
                VectorSearchResult(
                    id=record.id,
                    score=score,
                    payload=record.payload,
                )
            )

        results.sort(key=lambda result: result.score, reverse=True)
        return results[:top_k]

    def delete_document(self, document_id: str) -> None:
        self.records = [record for record in self.records if record.payload.get("document_id") != document_id]


@pytest.fixture
def db_session(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'test_sessions.db'}", connect_args={"check_same_thread": False})
    testing_session_local = sessionmaker(bind=engine, autocommit=False, autoflush=False, class_=Session)
    Base.metadata.create_all(bind=engine)

    session = testing_session_local()
    try:
        yield session
    finally:
        app.dependency_overrides.clear()
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture
def client(db_session: Session):
    def override_db():
        yield db_session

    app.dependency_overrides[get_db] = override_db
    return TestClient(app)


def create_session(db: Session, session_id: str, title: str) -> ChatSession:
    session = ChatSession(id=session_id, title=title)
    db.add(session)
    db.commit()
    db.refresh(session)
    return session


def test_create_session_route(client: TestClient) -> None:
    response = client.post("/api/sessions", json={"title": "Research Session"})

    assert response.status_code == 201
    body = response.json()
    assert body["title"] == "Research Session"
    assert body["id"]


def test_list_sessions_route(client: TestClient, db_session: Session) -> None:
    create_session(db_session, "session-a", "Alpha Session")
    create_session(db_session, "session-b", "Beta Session")

    response = client.get("/api/sessions")

    assert response.status_code == 200
    body = response.json()
    assert len(body["sessions"]) == 2
    titles = {session["title"] for session in body["sessions"]}
    assert titles == {"Alpha Session", "Beta Session"}


def test_get_session_messages_route(client: TestClient, db_session: Session) -> None:
    session = create_session(db_session, "session-messages", "Messages Session")
    db_session.add(
        ChatMessage(
            id="message-1",
            session_id=session.id,
            role=ChatRole.USER,
            content="What is FastAPI?",
        )
    )
    db_session.add(
        ChatMessage(
            id="message-2",
            session_id=session.id,
            role=ChatRole.ASSISTANT,
            content="FastAPI is a web framework.",
        )
    )
    db_session.commit()

    response = client.get(f"/api/sessions/{session.id}/messages")

    assert response.status_code == 200
    body = response.json()
    assert body["session_id"] == session.id
    assert len(body["messages"]) == 2
    assert body["messages"][0]["role"] == "user"
    assert body["messages"][1]["role"] == "assistant"


def test_chat_query_appends_messages_to_correct_session(client: TestClient, db_session: Session) -> None:
    vector_store = MemoryVectorStore()
    vector_store.records.append(
        VectorRecord(
            id="chunk-1",
            vector=[1.0, 0.0],
            payload={
                "chunk_id": "chunk-1",
                "document_id": "doc-1",
                "filename": "backend.txt",
                "page_number": None,
                "chunk_index": 0,
                "text": "FastAPI is used in the backend API layer.",
            },
        )
    )

    chat_service = ChatService(
        embedder=FastAPIEmbeddingService(),
        retrieval_service=RetrievalService(vector_store=vector_store, min_score=0.3),
        answer_service=AnswerService(llm_service=StaticLLMService(), prompt_builder=PromptBuilder()),
    )

    def override_chat_service() -> ChatService:
        return chat_service

    app.dependency_overrides[get_chat_service] = override_chat_service

    target_session = create_session(db_session, "session-target", "Target Session")
    other_session = create_session(db_session, "session-other", "Other Session")

    response = client.post(
        "/api/chat/query",
        json={
            "session_id": target_session.id,
            "question": "Is FastAPI used?",
        },
    )

    assert response.status_code == 200

    target_messages = db_session.scalars(
        select(ChatMessage).where(ChatMessage.session_id == target_session.id).order_by(ChatMessage.created_at)
    ).all()
    other_messages = db_session.scalars(select(ChatMessage).where(ChatMessage.session_id == other_session.id)).all()

    assert len(target_messages) == 2
    assert target_messages[0].role == ChatRole.USER
    assert target_messages[0].content == "Is FastAPI used?"
    assert target_messages[1].role == ChatRole.ASSISTANT
    assert target_messages[1].content == "FastAPI is used in the backend. [S1]"
    assert other_messages == []

    refreshed_session = db_session.get(ChatSession, target_session.id)
    assert refreshed_session is not None
    assert refreshed_session.updated_at is not None
