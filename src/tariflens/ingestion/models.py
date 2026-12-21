"""Data models for parsed PDF documents."""

from __future__ import annotations

from pydantic import BaseModel, Field


class PageContent(BaseModel):
    """Extracted text and table rows for a single PDF page (1-indexed)."""

    page_number: int
    text: str
    tables: list[list[list[str]]] = Field(default_factory=list)


class ParsedDocument(BaseModel):
    """Canonical representation of a parsed tariff PDF."""

    doc_hash: str
    parser_version: str
    source_path: str
    num_pages: int
    pages: list[PageContent]
    full_text: str
    cache_hit: bool = False

    def get_page_text(self, page_number: int) -> str | None:
        """Return raw text for a 1-indexed page number, or None if out of range."""
        for page in self.pages:
            if page.page_number == page_number:
                return page.text
        return None
