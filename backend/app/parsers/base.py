from abc import ABC, abstractmethod
from dataclasses import dataclass, field
import re
from pathlib import Path


class DocumentParsingError(Exception):
    pass


@dataclass(frozen=True)
class ParsedSegment:
    text: str
    page_number: int | None = None


@dataclass(frozen=True)
class ParsedDocument:
    segments: list[ParsedSegment] = field(default_factory=list)
    page_count: int | None = None


class BaseParser(ABC):
    @abstractmethod
    def parse(self, file_path: Path) -> ParsedDocument:
        raise NotImplementedError

    def normalize_text(self, text: str) -> str:
        normalized = text.replace("\r\n", "\n").replace("\r", "\n")
        normalized = re.sub(r"[ \t]+", " ", normalized)
        normalized = re.sub(r"\n{3,}", "\n\n", normalized)
        return normalized.strip()
