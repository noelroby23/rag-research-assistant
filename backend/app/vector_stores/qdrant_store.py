from app.core.config import settings
from app.vector_stores.base import VectorRecord, VectorSearchResult, VectorStore, VectorStoreError


class QdrantVectorStore(VectorStore):
    def __init__(
        self,
        url: str | None = None,
        api_key: str | None = None,
        collection_name: str | None = None,
        timeout_seconds: float | None = None,
    ) -> None:
        self.url = url or settings.qdrant_url
        self.api_key = api_key or settings.qdrant_api_key
        self.collection_name = collection_name or settings.qdrant_collection_name
        self.timeout_seconds = timeout_seconds or settings.qdrant_timeout_seconds
        self._client = None

    @property
    def client(self):
        if self._client is None:
            try:
                from qdrant_client import QdrantClient
            except ImportError as exc:
                raise VectorStoreError("Vector indexing requires the 'qdrant-client' package.") from exc

            self._client = QdrantClient(url=self.url, api_key=self.api_key, timeout=self.timeout_seconds)
        return self._client

    def upsert(self, records: list[VectorRecord]) -> None:
        if not records:
            return

        vector_size = len(records[0].vector)
        self._ensure_collection(vector_size)

        try:
            from qdrant_client.http import models as qdrant_models
        except ImportError as exc:
            raise VectorStoreError("Vector indexing requires the 'qdrant-client' package.") from exc

        points = [
            qdrant_models.PointStruct(id=record.id, vector=record.vector, payload=record.payload)
            for record in records
        ]

        try:
            self.client.upsert(collection_name=self.collection_name, points=points, wait=True)
        except Exception as exc:
            raise VectorStoreError(f"Failed to index vectors in Qdrant: {exc}") from exc

    def search(
        self,
        query_vector: list[float],
        top_k: int,
        document_ids: list[str] | None = None,
    ) -> list[VectorSearchResult]:
        try:
            from qdrant_client.http import models as qdrant_models
        except ImportError as exc:
            raise VectorStoreError("Vector search requires the 'qdrant-client' package.") from exc

        if not self.client.collection_exists(collection_name=self.collection_name):
            return []

        query_filter = None
        if document_ids:
            query_filter = qdrant_models.Filter(
                must=[
                    qdrant_models.FieldCondition(
                        key="document_id",
                        match=qdrant_models.MatchAny(any=document_ids),
                    )
                ]
            )

        try:
            results = self.client.search(
                collection_name=self.collection_name,
                query_vector=query_vector,
                limit=top_k,
                query_filter=query_filter,
            )
        except Exception as exc:
            raise VectorStoreError(f"Failed to search vectors in Qdrant: {exc}") from exc

        return [
            VectorSearchResult(id=str(result.id), score=float(result.score), payload=dict(result.payload or {}))
            for result in results
        ]

    def delete_document(self, document_id: str) -> None:
        try:
            from qdrant_client.http import models as qdrant_models
        except ImportError as exc:
            raise VectorStoreError("Vector indexing requires the 'qdrant-client' package.") from exc

        try:
            if not self.client.collection_exists(collection_name=self.collection_name):
                return

            self.client.delete(
                collection_name=self.collection_name,
                points_selector=qdrant_models.FilterSelector(
                    filter=qdrant_models.Filter(
                        must=[
                            qdrant_models.FieldCondition(
                                key="document_id",
                                match=qdrant_models.MatchValue(value=document_id),
                            )
                        ]
                    )
                ),
                wait=True,
            )
        except Exception as exc:
            raise VectorStoreError(f"Failed to delete document vectors from Qdrant: {exc}") from exc

    def _ensure_collection(self, vector_size: int) -> None:
        try:
            from qdrant_client.http import models as qdrant_models
        except ImportError as exc:
            raise VectorStoreError("Vector indexing requires the 'qdrant-client' package.") from exc

        try:
            if self.client.collection_exists(collection_name=self.collection_name):
                return

            self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config=qdrant_models.VectorParams(
                    size=vector_size,
                    distance=qdrant_models.Distance.COSINE,
                ),
            )
        except Exception as exc:
            raise VectorStoreError(f"Failed to initialize Qdrant collection: {exc}") from exc
