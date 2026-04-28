from dataclasses import dataclass

from app.parsers.base import ParsedDocument


@dataclass(frozen=True)
class ChunkingConfig:
    chunk_size: int = 1000
    chunk_overlap: int = 200

    def __post_init__(self) -> None:
        if self.chunk_size <= 0:
            raise ValueError("chunk_size must be greater than zero")
        if self.chunk_overlap < 0:
            raise ValueError("chunk_overlap cannot be negative")
        if self.chunk_overlap >= self.chunk_size:
            raise ValueError("chunk_overlap must be smaller than chunk_size")


@dataclass(frozen=True)
class ChunkedSegment:
    chunk_index: int
    text: str
    page_number: int | None
    token_count: int
    character_count: int


class TextChunker:
    def __init__(self, config: ChunkingConfig | None = None) -> None:
        self.config = config or ChunkingConfig()

    def chunk_document(self, document: ParsedDocument) -> list[ChunkedSegment]:
        chunks: list[ChunkedSegment] = []
        chunk_index = 0

        for segment in document.segments:
            segment_text = segment.text.strip()
            if not segment_text:
                continue

            start = 0
            while start < len(segment_text):
                end = min(start + self.config.chunk_size, len(segment_text))
                split_at = self._find_split_index(segment_text, start, end)
                chunk_text = segment_text[start:split_at].strip()

                if not chunk_text:
                    if split_at >= len(segment_text):
                        break
                    start = split_at + 1
                    continue

                chunks.append(
                    ChunkedSegment(
                        chunk_index=chunk_index,
                        text=chunk_text,
                        page_number=segment.page_number,
                        token_count=len(chunk_text.split()),
                        character_count=len(chunk_text),
                    )
                )
                chunk_index += 1

                if split_at >= len(segment_text):
                    break

                start = max(split_at - self.config.chunk_overlap, start + 1)

        return chunks

    def _find_split_index(self, text: str, start: int, end: int) -> int:
        if end >= len(text):
            return len(text)

        candidate = max(start + int(self.config.chunk_size * 0.6), start + 1)
        whitespace_index = text.rfind(" ", candidate, end)
        newline_index = text.rfind("\n", candidate, end)
        split_at = max(whitespace_index, newline_index)
        return split_at if split_at > start else end
