from app.parsers.base import BaseParser, DocumentParsingError
from app.parsers.markdown_parser import MarkdownParser
from app.parsers.pdf_parser import PDFParser
from app.parsers.text_parser import TextParser
from app.parsers.word_parser import DOCXParser


class ParserRegistry:
    def __init__(self) -> None:
        self._parsers: dict[str, BaseParser] = {
            ".pdf": PDFParser(),
            ".docx": DOCXParser(),
            ".txt": TextParser(),
            ".md": MarkdownParser(),
        }

    def get_parser(self, extension: str) -> BaseParser:
        parser = self._parsers.get(extension.lower())
        if parser is None:
            raise DocumentParsingError(f"No parser is registered for '{extension}'.")
        return parser
