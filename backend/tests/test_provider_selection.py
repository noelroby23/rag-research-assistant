from app.api.dependencies import get_embedding_service, get_llm_service
from app.core.config import settings
from app.embeddings.local_service import LocalEmbeddingService
from app.embeddings.openai_service import OpenAIEmbeddingService
from app.llm.gemini_service import GeminiLLMService
from app.llm.openai_service import OpenAIChatService


def test_embedding_provider_selection_supports_local_and_openai() -> None:
    original_provider = settings.embedding_provider

    try:
        settings.embedding_provider = "local"
        assert isinstance(get_embedding_service(), LocalEmbeddingService)

        settings.embedding_provider = "openai"
        assert isinstance(get_embedding_service(), OpenAIEmbeddingService)
    finally:
        settings.embedding_provider = original_provider


def test_llm_provider_selection_supports_gemini_and_openai() -> None:
    original_provider = settings.llm_provider

    try:
        settings.llm_provider = "gemini"
        assert isinstance(get_llm_service(), GeminiLLMService)

        settings.llm_provider = "openai"
        assert isinstance(get_llm_service(), OpenAIChatService)
    finally:
        settings.llm_provider = original_provider
