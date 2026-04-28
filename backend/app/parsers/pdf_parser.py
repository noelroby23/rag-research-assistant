from pathlib import Path

from app.parsers.base import BaseParser, DocumentParsingError, ParsedDocument, ParsedSegment


class PDFParser(BaseParser):
    def parse(self, file_path: Path) -> ParsedDocument:
        try:
            from pypdf import PdfReader
        except ImportError as exc:
            raise DocumentParsingError("PDF parsing requires the 'pypdf' package.") from exc

        try:
            reader = PdfReader(str(file_path))
        except Exception as exc:
            raise DocumentParsingError(f"Failed to open PDF file: {exc}") from exc

        segments: list[ParsedSegment] = []
        for page_index, page in enumerate(reader.pages, start=1):
            try:
                page_text = page.extract_text() or ""
            except Exception as exc:
                raise DocumentParsingError(f"Failed to extract text from PDF page {page_index}: {exc}") from exc

            normalized_text = self.normalize_text(page_text)
            if normalized_text:
                segments.append(ParsedSegment(text=normalized_text, page_number=page_index))

        return ParsedDocument(segments=segments, page_count=len(reader.pages))
