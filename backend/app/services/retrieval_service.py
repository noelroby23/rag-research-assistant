from dataclasses import dataclass

from app.vector_stores.base import VectorSearchResult, VectorStore


@dataclass(frozen=True)
class RetrievedChunk:
    chunk_id: str
    document_id: str
    filename: str
    page_number: int | None
    chunk_index: int
    text: str
    score: float
    source_label: str


class RetrievalResultError(Exception):
    pass


class RetrievalService:
    def __init__(self, vector_store: VectorStore, min_score: float) -> None:
        self.vector_store = vector_store
        self.min_score = min_score

    def retrieve(
        self,
        query_vector: list[float],
        top_k: int,
        document_ids: list[str] | None = None,
    ) -> list[RetrievedChunk]:
        raw_results = self.vector_store.search(
            query_vector=query_vector,
            top_k=top_k,
            document_ids=document_ids or [],
        )
        strong_results = [result for result in raw_results if result.score >= self.min_score]
        return [self._to_retrieved_chunk(result, index) for index, result in enumerate(strong_results, start=1)]

    def _to_retrieved_chunk(self, result: VectorSearchResult, index: int) -> RetrievedChunk:
        payload = result.payload
        invalid_keys = [
            key
            for key in ("chunk_id", "document_id", "filename", "chunk_index", "text")
            if key not in payload or payload[key] in (None, "")
        ]
        if invalid_keys:
            missing = ", ".join(invalid_keys)
            raise RetrievalResultError(f"Retrieved vector payload is missing required fields: {missing}")

        return RetrievedChunk(
            chunk_id=str(payload["chunk_id"]),
            document_id=str(payload["document_id"]),
            filename=str(payload["filename"]),
            page_number=payload.get("page_number"),
            chunk_index=int(payload["chunk_index"]),
            text=str(payload["text"]),
            score=float(result.score),
            source_label=f"S{index}",
        )
