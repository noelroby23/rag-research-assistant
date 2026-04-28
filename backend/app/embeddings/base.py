from abc import ABC, abstractmethod


class EmbeddingServiceError(Exception):
    pass


class EmbeddingService(ABC):
    @abstractmethod
    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        raise NotImplementedError
