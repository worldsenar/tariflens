"""Independent Python Evidence Tracking verifier for extracted tariff fields."""

from __future__ import annotations

import re

from tariflens.extraction.schemas import (
    TARIFF_FIELD_NAMES,
    ExtractedField,
    FieldStatus,
    TariffExtraction,
    TaxBasis,
    parse_german_number,
)
from tariflens.ingestion.models import ParsedDocument

_WS_RE = re.compile(r"\s+")
_NUM_TOKEN_RE = re.compile(r"[-+]?\d{1,3}(?:\.\d{3})*(?:,\d+)?|[-+]?\d+(?:[.,]\d+)?")
_NO_BINDING_RE = re.compile(r"\b(?:ohne\s+bindung|keine\s+bindung|unbefristet)\b", re.IGNORECASE)


def _normalize_text(text: str) -> str:
    """Normalize whitespace, NBSP, and soft hyphens for robust quote matching."""
    cleaned = text.replace("\u00a0", " ").replace("\u00ad", "")
    # Join simple line-break hyphenations like "Vertrags-\nlaufzeit".
    cleaned = re.sub(r"-\s*\n\s*", "-", cleaned)
    return _WS_RE.sub(" ", cleaned).strip()


def _extract_numbers_from_quote(quote: str) -> list[float]:
    values: list[float] = []
    for match in _NUM_TOKEN_RE.finditer(quote):
        parsed = parse_german_number(match.group(0))
        if parsed is not None:
            values.append(parsed)
    return values


def _quote_supports_value(field_name: str, field: ExtractedField, quote: str) -> bool:
    expected = field.numeric_value()
    if expected is None:
        return True
    if (
        field_name == "mindestvertragsdauer_monate"
        and abs(expected) < 1e-6
        and _NO_BINDING_RE.search(quote)
    ):
        return True
    numbers = _extract_numbers_from_quote(quote)
    return any(abs(n - expected) <= 1e-2 for n in numbers)


def _has_tax_contradiction(tax_basis: TaxBasis, quote: str) -> str | None:
    if tax_basis == TaxBasis.UNKNOWN:
        return None
    lower = quote.lower()
    has_brutto = any(tok in lower for tok in ("brutto", "inkl. 20", "inkl. ust", "inkl. mwst"))
    has_netto = any(
        tok in lower for tok in ("netto", "zzgl. 20", "zzgl. ust", "exkl. ust", "zzgl. mwst")
    )
    if tax_basis == TaxBasis.BRUTTO and has_netto and not has_brutto:
        return "tax_basis is 'brutto' but quote explicitly states 'netto'."
    if tax_basis == TaxBasis.NETTO and has_brutto and not has_netto:
        return "tax_basis is 'netto' but quote explicitly states 'brutto'."
    return None


def _verify_field(field_name: str, field: ExtractedField, doc: ParsedDocument) -> ExtractedField:
    # Preserve extraction_failed as-is.
    if field.status == FieldStatus.EXTRACTION_FAILED:
        return field

    # Ambiguous fields must never be promoted to verified.
    if field.status == FieldStatus.AMBIGUOUS:
        return field

    # Missing field consistency check.
    if field.status == FieldStatus.NOT_PRESENT:
        if field.value is not None:
            return field.model_copy(
                update={
                    "status": FieldStatus.NEEDS_REVIEW,
                    "verification_note": "Marked not_present but contains a non-null value.",
                }
            )
        return field

    quote = (field.source_text or "").strip()
    if not quote:
        return field.model_copy(
            update={
                "status": FieldStatus.NEEDS_REVIEW,
                "verification_note": "Missing source_text citation.",
            }
        )

    if field.source_page is None or not (1 <= field.source_page <= doc.num_pages):
        return field.model_copy(
            update={
                "status": FieldStatus.NEEDS_REVIEW,
                "verification_note": f"Invalid source_page: {field.source_page}.",
            }
        )

    norm_quote = _normalize_text(quote)
    page_text = doc.get_page_text(field.source_page) or ""
    norm_page = _normalize_text(page_text)

    if norm_quote not in norm_page:
        # Check if the citation actually appears on a different page.
        found_other_page = None
        for page in doc.pages:
            if page.page_number != field.source_page and norm_quote in _normalize_text(page.text):
                found_other_page = page.page_number
                break
        if found_other_page is not None:
            note = f"Quote found on page {found_other_page}, not declared page {field.source_page}."
        else:
            note = f"Quote not found verbatim on page {field.source_page}."
        return field.model_copy(update={"status": FieldStatus.NEEDS_REVIEW, "verification_note": note})

    if not _quote_supports_value(field_name, field, quote):
        return field.model_copy(
            update={
                "status": FieldStatus.NEEDS_REVIEW,
                "verification_note": (
                    f"Extracted value {field.value!r} does not match any number in source_text."
                ),
            }
        )

    tax_error = _has_tax_contradiction(field.tax_basis, quote)
    if tax_error is not None:
        return field.model_copy(
            update={
                "status": FieldStatus.NEEDS_REVIEW,
                "verification_note": tax_error,
            }
        )

    return field.model_copy(
        update={
            "status": FieldStatus.VERIFIED,
            "verification_note": None,
        }
    )


def verify_extraction(extraction: TariffExtraction, doc: ParsedDocument) -> TariffExtraction:
    """Independently verify all extracted tariff fields against the parsed PDF."""
    updates: dict[str, ExtractedField] = {}
    for field_name in TARIFF_FIELD_NAMES:
        field = getattr(extraction, field_name)
        updates[field_name] = _verify_field(field_name, field, doc)
    return extraction.model_copy(update=updates)
