"""Pydantic schemas for structured Austrian tariff extraction and inference metrics."""

from __future__ import annotations

import re
from enum import Enum

from pydantic import BaseModel, Field

TARIFF_FIELD_NAMES: tuple[str, ...] = (
    "arbeitspreis",
    "grundpreis",
    "preisgarantie_monate",
    "mindestvertragsdauer_monate",
    "neukundenbonus",
    "gratismonate",
    "kuendigungsfrist_wochen",
)

_NUMBER_RE = re.compile(r"[-+]?\d{1,3}(?:[.\s\u00a0]\d{3})+(?:,\d+)?|[-+]?\d+(?:[.,]\d+)?")


def parse_german_number(text: str | float | None) -> float | None:
    """Parse a German/Austrian or standard decimal number into a float.

    Examples:
        "14,90" -> 14.9
        "1.200,50" -> 1200.5
        "32.40" -> 32.4
        "3.500" -> 3500.0
    """
    if text is None or isinstance(text, bool):
        return None
    if isinstance(text, (int, float)):
        return float(text)

    raw = str(text).strip().replace("\u00a0", " ")
    if not raw:
        return None

    match = _NUMBER_RE.search(raw)
    if not match:
        return None

    token = match.group(0).replace(" ", "")
    if "," in token and "." in token:
        # Assume the last separator is the decimal marker.
        if token.rfind(",") > token.rfind("."):
            normalized = token.replace(".", "").replace(",", ".")
        else:
            normalized = token.replace(",", "")
    elif "," in token:
        normalized = token.replace(",", ".")
    elif re.fullmatch(r"[-+]?\d{1,3}(?:\.\d{3})+", token):
        # German thousands separator (e.g. "3.500").
        normalized = token.replace(".", "")
    else:
        normalized = token

    try:
        return float(normalized)
    except ValueError:
        return None


class FieldStatus(str, Enum):
    """Trust status assigned to each extracted tariff field."""

    VERIFIED = "verified"
    NEEDS_REVIEW = "needs_review"
    NOT_PRESENT = "not_present"
    AMBIGUOUS = "ambiguous"
    EXTRACTION_FAILED = "extraction_failed"


class TaxBasis(str, Enum):
    """Whether a monetary figure includes Austrian 20% USt (brutto) or not (netto)."""

    BRUTTO = "brutto"
    NETTO = "netto"
    UNKNOWN = "unknown"


class ExtractedField(BaseModel):
    """Single extracted field backed by an exact source citation."""

    value: float | int | str | None = None
    unit: str | None = None
    tax_basis: TaxBasis = TaxBasis.UNKNOWN
    source_page: int | None = None
    source_text: str | None = None
    status: FieldStatus = FieldStatus.NOT_PRESENT
    verification_note: str | None = None

    def numeric_value(self) -> float | None:
        """Return field value normalized to float when possible."""
        return parse_german_number(self.value)


class TariffExtraction(BaseModel):
    """Structured extraction result for a single Austrian Preisblatt/Tarifblatt version."""

    supplier: str | None = None
    tariff_name: str | None = None
    valid_from: str | None = None
    pricing_model: str | None = None  # e.g. "Fixpreis", "Float/ÖSPI", or None

    arbeitspreis: ExtractedField = Field(default_factory=ExtractedField)
    grundpreis: ExtractedField = Field(default_factory=ExtractedField)
    preisgarantie_monate: ExtractedField = Field(default_factory=ExtractedField)
    mindestvertragsdauer_monate: ExtractedField = Field(default_factory=ExtractedField)
    neukundenbonus: ExtractedField = Field(default_factory=ExtractedField)
    gratismonate: ExtractedField = Field(default_factory=ExtractedField)
    kuendigungsfrist_wochen: ExtractedField = Field(default_factory=ExtractedField)

    raw_warnings: list[str] = Field(default_factory=list)

    def iter_fields(self) -> list[tuple[str, ExtractedField]]:
        """Return all tracked tariff fields as (name, ExtractedField) tuples."""
        return [(name, getattr(self, name)) for name in TARIFF_FIELD_NAMES]

    def has_review_required(self) -> bool:
        """True if any field requires human review or failed extraction."""
        review_statuses = {
            FieldStatus.NEEDS_REVIEW,
            FieldStatus.AMBIGUOUS,
            FieldStatus.EXTRACTION_FAILED,
        }
        return any(field.status in review_statuses for _, field in self.iter_fields())


class InferenceMetrics(BaseModel):
    """Technical metrics captured during an LLM extraction call."""

    model: str
    ttft_ms: float = 0.0
    total_latency_ms: float = 0.0
    prompt_tokens: int = 0
    cached_tokens: int = 0
    completion_tokens: int = 0
    tokens_per_second: float = 0.0
    retries: int = 0
    validation_status: str = "ok"
