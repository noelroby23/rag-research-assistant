from pathlib import Path

from app.parsers.base import BaseParser, ParsedDocument, ParsedSegment


class MarkdownParser(BaseParser):
    def parse(self, file_path: Path) -> ParsedDocument:
        raw_text = file_path.read_bytes().decode("utf-8", errors="replace")
        text = self.normalize_text(raw_text)
        segments = [ParsedSegment(text=text)] if text else []
        return ParsedDocument(segments=segments, page_count=None)
