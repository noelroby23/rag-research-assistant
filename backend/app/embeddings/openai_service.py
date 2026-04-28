from app.core.config import settings
from app.embeddings.base import EmbeddingService, EmbeddingServiceError


class OpenAIEmbeddingService(EmbeddingService):
    def __init__(self, api_key: str | None = None, model: str | None = None) -> None:
        self.api_key = api_key or settings.openai_api_key
        self.model = model or settings.embedding_model

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []

        if not self.api_key:
            raise EmbeddingServiceError("OPENAI_API_KEY is not configured.")

        try:
            from openai import OpenAI
        except ImportError as exc:
            raise EmbeddingServiceError("Embedding generation requires the 'openai' package.") from exc

        try:
            client = OpenAI(api_key=self.api_key)
            response = client.embeddings.create(model=self.model, input=texts)
        except Exception as exc:
            raise EmbeddingServiceError(f"Failed to generate embeddings: {exc}") from exc

        embeddings = [item.embedding for item in response.data]
        if len(embeddings) != len(texts):
            raise EmbeddingServiceError("Embedding provider returned an unexpected number of embeddings.")

        return embeddings
