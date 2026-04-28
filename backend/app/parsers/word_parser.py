from pathlib import Path

from app.parsers.base import BaseParser, DocumentParsingError, ParsedDocument, ParsedSegment


class DOCXParser(BaseParser):
    def parse(self, file_path: Path) -> ParsedDocument:
        try:
            from docx import Document as WordDocument
        except ImportError as exc:
            raise DocumentParsingError("DOCX parsing requires the 'python-docx' package.") from exc

        try:
            document = WordDocument(str(file_path))
        except Exception as exc:
            raise DocumentParsingError(f"Failed to open DOCX file: {exc}") from exc

        paragraphs = [paragraph.text for paragraph in document.paragraphs if paragraph.text.strip()]
        text = self.normalize_text("\n\n".join(paragraphs))
        segments = [ParsedSegment(text=text)] if text else []
        return ParsedDocument(segments=segments, page_count=None)
