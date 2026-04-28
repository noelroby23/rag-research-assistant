from app.core.config import settings
from app.embeddings.base import EmbeddingService, EmbeddingServiceError


class LocalEmbeddingService(EmbeddingService):
    def __init__(self, model_name: str | None = None) -> None:
        self.model_name = model_name or settings.embedding_model
        self._model = None

    @property
    def model(self):
        if self._model is None:
            try:
                from sentence_transformers import SentenceTransformer
            except ImportError as exc:
                raise EmbeddingServiceError(
                    "Local embeddings require the 'sentence-transformers' package."
                ) from exc

            try:
                self._model = SentenceTransformer(self.model_name)
            except Exception as exc:
                raise EmbeddingServiceError(f"Failed to load local embedding model: {exc}") from exc

        return self._model

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []

        try:
            embeddings = self.model.encode(texts, convert_to_numpy=True, normalize_embeddings=True)
        except Exception as exc:
            raise EmbeddingServiceError(f"Failed to generate local embeddings: {exc}") from exc

        return embeddings.tolist()
