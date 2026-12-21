"""PDF parser using pdfplumber with PyMuPDF (fitz) fallback and Document Cache."""

from __future__ import annotations

import hashlib
from pathlib import Path

import pdfplumber
import pymupdf

from tariflens.ingestion.cache import DocumentCache
from tariflens.ingestion.models import PageContent, ParsedDocument

PARSER_VERSION = "pdfplumber-v1.0"


def compute_file_sha256(path: str | Path) -> str:
    """Compute SHA-256 hex digest for a file."""
    digest = hashlib.sha256()
    with Path(path).open("rb") as fp:
        for chunk in iter(lambda: fp.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _clean_table_rows(raw_tables: list[list[list[str | None]]]) -> list[list[list[str]]]:
    cleaned: list[list[list[str]]] = []
    for table in raw_tables:
        rows: list[list[str]] = []
        for row in table or []:
            rows.append([(cell or "").strip() for cell in row])
        if rows:
            cleaned.append(rows)
    return cleaned


def _extract_with_pymupdf(path: Path) -> list[PageContent]:
    pages: list[PageContent] = []
    with pymupdf.open(str(path)) as doc:
        for idx, page in enumerate(doc, start=1):
            text = (page.get_text("text") or "").strip()
            pages.append(PageContent(page_number=idx, text=text, tables=[]))
    return pages


def _extract_with_pdfplumber(path: Path) -> list[PageContent]:
    pages: list[PageContent] = []
    with pdfplumber.open(str(path)) as pdf:
        pymupdf_doc = None
        try:
            for idx, page in enumerate(pdf.pages, start=1):
                text = (page.extract_text() or "").strip()
                tables = _clean_table_rows(page.extract_tables() or [])

                # Page-level fallback to PyMuPDF if pdfplumber returns no text.
                if not text:
                    if pymupdf_doc is None:
                        pymupdf_doc = pymupdf.open(str(path))
                    if idx - 1 < len(pymupdf_doc):
                        text = (pymupdf_doc[idx - 1].get_text("text") or "").strip()

                pages.append(PageContent(page_number=idx, text=text, tables=tables))
        finally:
            if pymupdf_doc is not None:
                pymupdf_doc.close()
    return pages


def format_full_text(pages: list[PageContent]) -> str:
    """Join pages with explicit [Seite N] markers for page-aware extraction."""
    blocks = [f"[Seite {page.page_number}]\n{page.text}".strip() for page in pages]
    return "\n\n".join(blocks)


def parse_pdf(
    pdf_path: str | Path,
    cache: DocumentCache | None = None,
    enable_cache: bool = True,
    parser_version: str = PARSER_VERSION,
) -> ParsedDocument:
    """Parse a PDF into page-indexed text and tables with optional Document Cache."""
    path = Path(pdf_path).resolve()
    if not path.is_file():
        raise FileNotFoundError(f"PDF file not found: {path}")

    doc_hash = compute_file_sha256(path)

    if enable_cache and cache is not None:
        cached = cache.get(doc_hash, parser_version)
        if cached is not None:
            return cached

    try:
        pages = _extract_with_pdfplumber(path)
    except (OSError, ValueError, RuntimeError):
        pages = _extract_with_pymupdf(path)

    document = ParsedDocument(
        doc_hash=doc_hash,
        parser_version=parser_version,
        source_path=str(path),
        num_pages=len(pages),
        pages=pages,
        full_text=format_full_text(pages),
        cache_hit=False,
    )

    if enable_cache and cache is not None:
        cache.set(document)

    return document
