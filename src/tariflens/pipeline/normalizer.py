"""Unit and tax normalization helpers for Austrian electricity tariffs (20% USt)."""

from __future__ import annotations

from tariflens.extraction.schemas import ExtractedField, FieldStatus, TaxBasis


def _is_usable(field: ExtractedField) -> bool:
    if field.status in {FieldStatus.NOT_PRESENT, FieldStatus.EXTRACTION_FAILED}:
        return False
    return field.numeric_value() is not None


def _apply_vat(value: float, tax_basis: TaxBasis, vat_rate: float) -> tuple[float, bool]:
    """Convert value to brutto using vat_rate; return (value_brutto, tax_assumed_unknown)."""
    if tax_basis == TaxBasis.NETTO:
        return value * (1.0 + vat_rate), False
    if tax_basis == TaxBasis.BRUTTO:
        return value, False
    return value, True


def normalize_arbeitspreis_brutto_ct(
    field: ExtractedField, vat_rate: float = 0.20
) -> tuple[float | None, bool]:
    """Normalize Arbeitspreis/Energiepreis to ct/kWh brutto."""
    if not _is_usable(field):
        return None, False
    val = field.numeric_value()
    assert val is not None
    unit = (field.unit or "ct/kWh").lower().replace(" ", "")
    if "€/kwh" in unit or "eur/kwh" in unit:
        val = val * 100.0
    brutto, unknown_tax = _apply_vat(val, field.tax_basis, vat_rate)
    return round(brutto, 4), unknown_tax


def normalize_grundpreis_brutto_eur_year(
    field: ExtractedField, vat_rate: float = 0.20
) -> tuple[float | None, bool]:
    """Normalize Grundpreis/Grundpauschale to €/Jahr brutto."""
    if not _is_usable(field):
        return None, False
    val = field.numeric_value()
    assert val is not None
    unit = (field.unit or "€/Monat").lower().replace(" ", "")
    if "monat" in unit or "/m" in unit:
        annual = val * 12.0
    else:
        annual = val
    brutto, unknown_tax = _apply_vat(annual, field.tax_basis, vat_rate)
    return round(brutto, 4), unknown_tax


def normalize_bonus_brutto_eur(
    field: ExtractedField, vat_rate: float = 0.20
) -> tuple[float | None, bool]:
    """Normalize Neukundenbonus/Wechselbonus to EUR brutto."""
    if not _is_usable(field):
        return None, False
    val = field.numeric_value()
    assert val is not None
    brutto, unknown_tax = _apply_vat(val, field.tax_basis, vat_rate)
    return round(brutto, 4), unknown_tax


def normalize_plain_number(field: ExtractedField) -> float | None:
    """Return numeric value for non-monetary fields (months, weeks)."""
    if not _is_usable(field):
        return None
    val = field.numeric_value()
    if val is None:
        return None
    return round(val, 4)
