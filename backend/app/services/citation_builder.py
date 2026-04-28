import re

from app.services.retrieval_service import RetrievedChunk


class CitationBuilder:
    source_label_pattern = re.compile(r"\[(S\d+)\]")

    def build_citations(
        self,
        answer: str,
        retrieved_chunks: list[RetrievedChunk],
    ) -> list[dict[str, object | None]]:
        referenced_chunks = self._extract_referenced_chunks(answer, retrieved_chunks)
        return [
            {
                "chunk_id": chunk.chunk_id,
                "document_id": chunk.document_id,
                "filename": chunk.filename,
                "page_number": chunk.page_number,
                "chunk_index": chunk.chunk_index,
            }
            for chunk in referenced_chunks
        ]

    def build_supporting_chunks(self, retrieved_chunks: list[RetrievedChunk]) -> list[dict[str, object | None]]:
        return [
            {
                "source_label": chunk.source_label,
                "chunk_id": chunk.chunk_id,
                "document_id": chunk.document_id,
                "filename": chunk.filename,
                "page_number": chunk.page_number,
                "chunk_index": chunk.chunk_index,
                "score": chunk.score,
                "text": chunk.text,
            }
            for chunk in retrieved_chunks
        ]

    def _extract_referenced_chunks(
        self,
        answer: str,
        retrieved_chunks: list[RetrievedChunk],
    ) -> list[RetrievedChunk]:
        referenced_labels: list[str] = []
        seen_labels: set[str] = set()

        for label in self.source_label_pattern.findall(answer):
            if label in seen_labels:
                continue
            seen_labels.add(label)
            referenced_labels.append(label)

        chunk_by_label = {chunk.source_label: chunk for chunk in retrieved_chunks}
        return [chunk_by_label[label] for label in referenced_labels if label in chunk_by_label]
