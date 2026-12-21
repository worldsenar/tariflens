"""Deterministic Annual Cost Impact calculator for Austrian electricity tariffs."""

from __future__ import annotations

from pydantic import BaseModel

from tariflens.extraction.schemas import TariffExtraction
from tariflens.pipeline.normalizer import (
    normalize_arbeitspreis_brutto_ct,
    normalize_bonus_brutto_eur,
    normalize_grundpreis_brutto_eur_year,
    normalize_plain_number,
)
from tariflens.pipeline.rules import RiskFlag


class AnnualCostBreakdown(BaseModel):
    """Annualized cost components in EUR brutto (AT 20% USt)."""

    energy_cost_eur: float | None = None
    base_fee_eur: float | None = None
    gratismonate_discount_eur: float = 0.0
    bonus_eur: float = 0.0
    total_first_year_eur: float | None = None
    total_recurring_year_eur: float | None = None
    tax_assumed_unknown: bool = False


class AnnualCostImpact(BaseModel):
    """Comparison of annual tariff costs between V1 and V2 for a target consumption."""

    annual_consumption_kwh: float
    vat_rate: float
    v1: AnnualCostBreakdown
    v2: AnnualCostBreakdown
    delta_first_year_eur: float | None = None
    delta_first_year_pct: float | None = None
    delta_recurring_eur: float | None = None
    delta_recurring_pct: float | None = None
    is_complete: bool = False
    pruefung_erforderlich: bool = False


def _compute_breakdown(
    extraction: TariffExtraction,
    annual_consumption_kwh: float,
    vat_rate: float,
) -> AnnualCostBreakdown:
    ap_ct, unk_ap = normalize_arbeitspreis_brutto_ct(extraction.arbeitspreis, vat_rate)
    gp_yr, unk_gp = normalize_grundpreis_brutto_eur_year(extraction.grundpreis, vat_rate)
    bonus_eur, unk_bonus = normalize_bonus_brutto_eur(extraction.neukundenbonus, vat_rate)
    gratismonate = normalize_plain_number(extraction.gratismonate) or 0.0

    tax_unknown = unk_ap or unk_gp or unk_bonus
    bonus_val = bonus_eur or 0.0

    if ap_ct is None or gp_yr is None:
        return AnnualCostBreakdown(
            energy_cost_eur=round((annual_consumption_kwh * ap_ct) / 100.0, 2)
            if ap_ct is not None
            else None,
            base_fee_eur=round(gp_yr, 2) if gp_yr is not None else None,
            bonus_eur=round(bonus_val, 2),
            tax_assumed_unknown=tax_unknown,
        )

    energy_cost = (annual_consumption_kwh * ap_ct) / 100.0
    gratis_discount = (max(0.0, min(12.0, gratismonate)) / 12.0) * energy_cost
    recurring = energy_cost + gp_yr
    first_year = recurring - gratis_discount - bonus_val

    return AnnualCostBreakdown(
        energy_cost_eur=round(energy_cost, 2),
        base_fee_eur=round(gp_yr, 2),
        gratismonate_discount_eur=round(gratis_discount, 2),
        bonus_eur=round(bonus_val, 2),
        total_first_year_eur=round(first_year, 2),
        total_recurring_year_eur=round(recurring, 2),
        tax_assumed_unknown=tax_unknown,
    )


def calculate_annual_cost_impact(
    v1: TariffExtraction,
    v2: TariffExtraction,
    annual_consumption_kwh: float = 3500.0,
    vat_rate: float = 0.20,
    risk_flags: list[RiskFlag] | None = None,
) -> AnnualCostImpact:
    """Calculate deterministic Year-1 and recurring annual cost impact (EUR brutto)."""
    b1 = _compute_breakdown(v1, annual_consumption_kwh, vat_rate)
    b2 = _compute_breakdown(v2, annual_consumption_kwh, vat_rate)

    complete = (
        b1.total_first_year_eur is not None
        and b2.total_first_year_eur is not None
        and b1.total_recurring_year_eur is not None
        and b2.total_recurring_year_eur is not None
    )

    delta_fy_eur: float | None = None
    delta_fy_pct: float | None = None
    delta_rec_eur: float | None = None
    delta_rec_pct: float | None = None

    if complete:
        assert b1.total_first_year_eur is not None and b2.total_first_year_eur is not None
        assert b1.total_recurring_year_eur is not None and b2.total_recurring_year_eur is not None
        delta_fy_eur = round(b2.total_first_year_eur - b1.total_first_year_eur, 2)
        if abs(b1.total_first_year_eur) > 1e-6:
            delta_fy_pct = round((delta_fy_eur / b1.total_first_year_eur) * 100.0, 2)

        delta_rec_eur = round(b2.total_recurring_year_eur - b1.total_recurring_year_eur, 2)
        if abs(b1.total_recurring_year_eur) > 1e-6:
            delta_rec_pct = round((delta_rec_eur / b1.total_recurring_year_eur) * 100.0, 2)

    has_risk = any(f.severity in {"warning", "high"} for f in (risk_flags or []))
    pruefung = (
        not complete
        or has_risk
        or b1.tax_assumed_unknown
        or b2.tax_assumed_unknown
        or v1.has_review_required()
        or v2.has_review_required()
    )

    return AnnualCostImpact(
        annual_consumption_kwh=annual_consumption_kwh,
        vat_rate=vat_rate,
        v1=b1,
        v2=b2,
        delta_first_year_eur=delta_fy_eur,
        delta_first_year_pct=delta_fy_pct,
        delta_recurring_eur=delta_rec_eur,
        delta_recurring_pct=delta_rec_pct,
        is_complete=complete,
        pruefung_erforderlich=pruefung,
    )
