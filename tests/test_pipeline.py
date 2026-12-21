"""Tests for normalization, deterministic diff, risk rules, cost impact, and workflow."""

from pathlib import Path

from tariflens.extraction import (
    ExtractedField,
    FieldStatus,
    RegexTariffExtractor,
    TariffExtraction,
    TaxBasis,
)
from tariflens.ingestion import DocumentCache
from tariflens.pipeline import (
    analyze_tariff_pair,
    calculate_annual_cost_impact,
    compare_tariffs,
    evaluate_risk_rules,
    format_report_summary,
)


def _field(
    val: float,
    unit: str,
    tax: TaxBasis = TaxBasis.UNKNOWN,
    status: FieldStatus = FieldStatus.VERIFIED,
) -> ExtractedField:
    return ExtractedField(value=val, unit=unit, tax_basis=tax, status=status)


def test_netto_brutto_and_month_year_equivalence_is_zero_diff() -> None:
    v1 = TariffExtraction(
        arbeitspreis=_field(15.0, "ct/kWh", TaxBasis.NETTO),
        grundpreis=_field(4.0, "€/Monat", TaxBasis.NETTO),
    )
    v2 = TariffExtraction(
        arbeitspreis=_field(18.0, "ct/kWh", TaxBasis.BRUTTO),
        grundpreis=_field(57.6, "€/Jahr", TaxBasis.BRUTTO),
    )
    diffs = {d.field_name: d for d in compare_tariffs(v1, v2, vat_rate=0.20)}
    assert diffs["arbeitspreis"].changed is False
    assert diffs["arbeitspreis"].delta_abs == 0.0
    assert diffs["grundpreis"].changed is False
    assert diffs["grundpreis"].delta_abs == 0.0


def test_annual_cost_impact_with_gratismonate_and_bonus() -> None:
    v1 = TariffExtraction(
        arbeitspreis=_field(20.0, "ct/kWh", TaxBasis.BRUTTO),
        grundpreis=_field(5.0, "€/Monat", TaxBasis.BRUTTO),
        gratismonate=_field(2, "Monate"),
        neukundenbonus=_field(60.0, "€", TaxBasis.BRUTTO),
    )
    v2 = TariffExtraction(
        arbeitspreis=_field(20.0, "ct/kWh", TaxBasis.BRUTTO),
        grundpreis=_field(5.0, "€/Monat", TaxBasis.BRUTTO),
    )
    # 3500 kWh * 20 ct = 700 EUR energy + 60 EUR base = 760 EUR recurring
    # V1 Year 1: 760 - (2/12)*700 (116.67) - 60 = 583.33 EUR
    impact = calculate_annual_cost_impact(v1, v2, annual_consumption_kwh=3500.0, vat_rate=0.20)
    assert impact.is_complete is True
    assert impact.v1.total_recurring_year_eur == 760.0
    assert impact.v2.total_recurring_year_eur == 760.0
    assert impact.v1.gratismonate_discount_eur == 116.67
    assert impact.v1.total_first_year_eur == 583.33
    assert impact.v2.total_first_year_eur == 760.0
    assert impact.delta_first_year_eur == 176.67
    assert impact.delta_recurring_eur == 0.0


def test_risk_rules_cover_price_float_and_bindungsfrist_over_12() -> None:
    v1 = TariffExtraction(
        pricing_model="Fixpreis",
        arbeitspreis=_field(18.0, "ct/kWh", TaxBasis.BRUTTO),
        preisgarantie_monate=_field(12, "Monate"),
        mindestvertragsdauer_monate=_field(12, "Monate"),
    )
    v2 = TariffExtraction(
        pricing_model="Float/ÖSPI",
        arbeitspreis=_field(20.0, "ct/kWh", TaxBasis.BRUTTO),
        mindestvertragsdauer_monate=_field(24, "Monate"),
    )
    diffs = compare_tariffs(v1, v2, vat_rate=0.20)
    codes = {f.code for f in evaluate_risk_rules(diffs, v1, v2)}
    assert "ARBEITSPREIS_INCREASE" in codes
    assert "PREISGARANTIE_REMOVED" in codes
    assert "BINDUNGSFRIST_EXTENDED" in codes
    assert "BINDUNGSFRIST_OVER_12M" in codes
    assert "PRICING_MODEL_CHANGED_TO_FLOAT" in codes


def test_end_to_end_analyze_tariff_pair_with_cache(tmp_path: Path) -> None:
    cache = DocumentCache(tmp_path / "cache")
    extractor = RegexTariffExtractor()

    # Pair 01: real brutto increase
    rep1 = analyze_tariff_pair(
        "datasets/synthetic/at_pair_01_v1.pdf",
        "datasets/synthetic/at_pair_01_v2.pdf",
        extractor=extractor,
        cache=cache,
    )
    assert rep1.has_changes is True
    assert rep1.cost_impact.is_complete is True
    assert rep1.cost_impact.delta_recurring_eur > 0
    assert rep1.cost_impact.pruefung_erforderlich is True
    assert rep1.v1_cache_hit is False
    summary = format_report_summary(rep1)
    assert "20% USt" in summary
    assert "ARBEITSPREIS_INCREASE" in summary

    # Repeat run hits Document Cache
    rep1_cached = analyze_tariff_pair(
        "datasets/synthetic/at_pair_01_v1.pdf",
        "datasets/synthetic/at_pair_01_v2.pdf",
        extractor=extractor,
        cache=cache,
    )
    assert rep1_cached.v1_cache_hit is True
    assert rep1_cached.v2_cache_hit is True

    # Pair 02: netto -> brutto equivalence across layout shift (zero diff!)
    rep2 = analyze_tariff_pair(
        "datasets/synthetic/at_pair_02_v1.pdf",
        "datasets/synthetic/at_pair_02_v2.pdf",
        extractor=extractor,
        cache=cache,
    )
    assert rep2.has_changes is False
    assert rep2.cost_impact.delta_recurring_eur == 0.0
