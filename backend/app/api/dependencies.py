from app.core.config import settings
from app.embeddings.base import EmbeddingService
from app.embeddings.local_service import LocalEmbeddingService
from app.embeddings.openai_service import OpenAIEmbeddingService
from app.llm.base import LLMService
from app.llm.gemini_service import GeminiLLMService
from app.llm.openai_service import OpenAIChatService
from app.services.answer_service import AnswerService
from app.services.chat_service import ChatService
from app.services.ingestion_service import DocumentIngestionService
from app.services.prompt_builder import PromptBuilder
from app.services.retrieval_service import RetrievalService
from app.vector_stores.qdrant_store import QdrantVectorStore


def get_embedding_service() -> EmbeddingService:
    if settings.embedding_provider == "local":
        return LocalEmbeddingService()
    if settings.embedding_provider == "openai":
        return OpenAIEmbeddingService()

    raise ValueError(f"Unsupported embedding provider: {settings.embedding_provider}")


def get_vector_store() -> QdrantVectorStore:
    return QdrantVectorStore()


def get_llm_service() -> LLMService:
    if settings.llm_provider == "gemini":
        return GeminiLLMService()
    if settings.llm_provider == "openai":
        return OpenAIChatService()

    raise ValueError(f"Unsupported LLM provider: {settings.llm_provider}")


def get_ingestion_service() -> DocumentIngestionService:
    return DocumentIngestionService(
        embedder=get_embedding_service(),
        vector_store=get_vector_store(),
    )


def get_chat_service() -> ChatService:
    vector_store = get_vector_store()
    retrieval_service = RetrievalService(
        vector_store=vector_store,
        min_score=settings.retrieval_score_threshold,
    )
    answer_service = AnswerService(
        llm_service=get_llm_service(),
        prompt_builder=PromptBuilder(),
    )
    return ChatService(
        embedder=get_embedding_service(),
        retrieval_service=retrieval_service,
        answer_service=answer_service,
    )
