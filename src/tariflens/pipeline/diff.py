"""Deterministic field-level comparison between two extracted tariff versions."""

from __future__ import annotations

from pydantic import BaseModel

from tariflens.extraction.schemas import (
    TARIFF_FIELD_NAMES,
    ExtractedField,
    FieldStatus,
    TariffExtraction,
)
from tariflens.pipeline.normalizer import (
    normalize_arbeitspreis_brutto_ct,
    normalize_bonus_brutto_eur,
    normalize_grundpreis_brutto_eur_year,
    normalize_plain_number,
)

_REVIEW_STATUSES = {
    FieldStatus.NEEDS_REVIEW,
    FieldStatus.AMBIGUOUS,
    FieldStatus.EXTRACTION_FAILED,
}


class FieldDiff(BaseModel):
    """Normalized comparison result for a single tariff field."""

    field_name: str
    unit_normalized: str
    v1_value: float | None = None
    v2_value: float | None = None
    delta_abs: float | None = None
    delta_pct: float | None = None
    changed: bool = False
    requires_review: bool = False
    v1_status: FieldStatus
    v2_status: FieldStatus
    note: str | None = None


def _normalize_for_field(
    field_name: str, field: ExtractedField, vat_rate: float
) -> tuple[float | None, str, bool]:
    if field_name == "arbeitspreis":
        val, unk = normalize_arbeitspreis_brutto_ct(field, vat_rate)
        return val, "ct/kWh (brutto)", unk
    if field_name == "grundpreis":
        val, unk = normalize_grundpreis_brutto_eur_year(field, vat_rate)
        return val, "€/Jahr (brutto)", unk
    if field_name == "neukundenbonus":
        val, unk = normalize_bonus_brutto_eur(field, vat_rate)
        return val, "€ (brutto)", unk
    if field_name == "kuendigungsfrist_wochen":
        return normalize_plain_number(field), "Wochen", False
    return normalize_plain_number(field), "Monate", False


def compare_tariffs(
    v1: TariffExtraction,
    v2: TariffExtraction,
    vat_rate: float = 0.20,
    tolerance: float = 0.01,
) -> list[FieldDiff]:
    """Compare all 7 tariff fields between V1 and V2 in normalized units."""
    diffs: list[FieldDiff] = []

    for name in TARIFF_FIELD_NAMES:
        f1: ExtractedField = getattr(v1, name)
        f2: ExtractedField = getattr(v2, name)

        n1, unit_norm, unk1 = _normalize_for_field(name, f1, vat_rate)
        n2, _, unk2 = _normalize_for_field(name, f2, vat_rate)

        requires_review = (
            f1.status in _REVIEW_STATUSES
            or f2.status in _REVIEW_STATUSES
            or unk1
            or unk2
        )

        notes: list[str] = []
        if unk1 or unk2:
            notes.append("Steuerbasis (brutto/netto) unbekannt — Annahme ohne USt.-Aufschlag.")
        if f1.status in _REVIEW_STATUSES:
            notes.append(f"V1 status={f1.status.value}")
        if f2.status in _REVIEW_STATUSES:
            notes.append(f"V2 status={f2.status.value}")

        delta_abs: float | None = None
        delta_pct: float | None = None
        changed = False

        if n1 is None and n2 is None:
            changed = False
        elif n1 is None or n2 is None:
            changed = True
            if n1 is None and n2 is not None:
                notes.append("Neu in V2 hinzugefügt.")
            else:
                notes.append("In V2 entfallen.")
        else:
            raw_delta = round(n2 - n1, 4)
            if abs(raw_delta) > tolerance:
                changed = True
                delta_abs = round(raw_delta, 2)
                if abs(n1) > 1e-6:
                    delta_pct = round((raw_delta / n1) * 100.0, 2)
            else:
                delta_abs = 0.0
                delta_pct = 0.0

        diffs.append(
            FieldDiff(
                field_name=name,
                unit_normalized=unit_norm,
                v1_value=round(n1, 2) if n1 is not None else None,
                v2_value=round(n2, 2) if n2 is not None else None,
                delta_abs=delta_abs,
                delta_pct=delta_pct,
                changed=changed,
                requires_review=requires_review,
                v1_status=f1.status,
                v2_status=f2.status,
                note="; ".join(notes) if notes else None,
            )
        )

    return diffs
