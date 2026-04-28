from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.embeddings.base import EmbeddingService
from app.models.chat import ChatMessage, ChatRole, ChatSession
from app.services.answer_service import AnswerService
from app.services.citation_builder import CitationBuilder
from app.services.retrieval_service import RetrievalResultError, RetrievalService


NOT_ENOUGH_INFORMATION_ANSWER = "The uploaded documents do not provide enough information to answer that question."


class ChatQueryError(Exception):
    pass


class ChatSessionNotFoundError(ChatQueryError):
    pass


class ChatProviderError(ChatQueryError):
    pass


@dataclass(frozen=True)
class ChatQueryResult:
    answer: str
    citations: list[dict[str, object | None]]
    supporting_chunks: list[dict[str, object | None]]
    retrieved_count: int
    message: ChatMessage


class ChatService:
    def __init__(
        self,
        embedder: EmbeddingService,
        retrieval_service: RetrievalService,
        answer_service: AnswerService,
        citation_builder: CitationBuilder | None = None,
    ) -> None:
        self.embedder = embedder
        self.retrieval_service = retrieval_service
        self.answer_service = answer_service
        self.citation_builder = citation_builder or CitationBuilder()

    def query(
        self,
        db: Session,
        session_id: str,
        question: str,
        document_ids: list[str] | None = None,
        top_k: int | None = None,
    ) -> ChatQueryResult:
        session = db.get(ChatSession, session_id)
        if session is None:
            raise ChatSessionNotFoundError("Session not found")

        try:
            query_vector = self._embed_query(question)
            effective_top_k = top_k or settings.default_top_k
            history = self._load_recent_history(db, session.id)
            retrieved_chunks = self.retrieval_service.retrieve(
                query_vector=query_vector,
                top_k=effective_top_k,
                document_ids=document_ids or [],
            )

            if not retrieved_chunks:
                answer = NOT_ENOUGH_INFORMATION_ANSWER
                citations: list[dict[str, object | None]] = []
                supporting_chunks: list[dict[str, object | None]] = []
            else:
                answer = self.answer_service.generate_answer(
                    question=question,
                    retrieved_chunks=retrieved_chunks,
                    chat_history=history,
                )
                citations = self.citation_builder.build_citations(answer, retrieved_chunks)
                supporting_chunks = self.citation_builder.build_supporting_chunks(retrieved_chunks)

            session.updated_at = datetime.now(timezone.utc)
            user_message = ChatMessage(
                id=str(uuid4()),
                session_id=session.id,
                role=ChatRole.USER,
                content=question,
            )
            assistant_message = ChatMessage(
                id=str(uuid4()),
                session_id=session.id,
                role=ChatRole.ASSISTANT,
                content=answer,
            )

            # Persist the user/assistant pair together so provider failures do not leave a half-finished turn.
            db.add(user_message)
            db.add(assistant_message)
            db.add(session)
            db.commit()
            db.refresh(assistant_message)

            return ChatQueryResult(
                answer=answer,
                citations=citations,
                supporting_chunks=supporting_chunks,
                retrieved_count=len(retrieved_chunks),
                message=assistant_message,
            )
        except (RetrievalResultError, TypeError, ValueError) as exc:
            db.rollback()
            raise ChatQueryError(str(exc)) from exc
        except Exception as exc:
            db.rollback()
            raise ChatProviderError(str(exc)) from exc

    def _embed_query(self, question: str) -> list[float]:
        embeddings = self.embedder.embed_texts([question])
        if len(embeddings) != 1:
            raise ChatQueryError("Embedding service returned an unexpected query embedding response.")
        return embeddings[0]

    def _load_recent_history(
        self,
        db: Session,
        session_id: str,
    ) -> list[ChatMessage]:
        history_limit = settings.prompt_history_message_limit
        messages = db.scalars(
            select(ChatMessage)
            .where(ChatMessage.session_id == session_id)
            .order_by(ChatMessage.created_at.desc())
            .limit(history_limit)
        ).all()
        return list(reversed(messages))
