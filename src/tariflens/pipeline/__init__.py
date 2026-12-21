"""Deterministic diff, business risk rules, annual cost impact, and workflow orchestration."""

from tariflens.pipeline.cost_impact import (
    AnnualCostBreakdown,
    AnnualCostImpact,
    calculate_annual_cost_impact,
)
from tariflens.pipeline.diff import FieldDiff, compare_tariffs
from tariflens.pipeline.normalizer import (
    normalize_arbeitspreis_brutto_ct,
    normalize_bonus_brutto_eur,
    normalize_grundpreis_brutto_eur_year,
    normalize_plain_number,
)
from tariflens.pipeline.rules import RiskFlag, evaluate_risk_rules
from tariflens.pipeline.workflow import (
    ComparisonReport,
    TariffExtractorProtocol,
    analyze_tariff_pair,
    format_report_summary,
)

__all__ = [
    "AnnualCostBreakdown",
    "AnnualCostImpact",
    "ComparisonReport",
    "FieldDiff",
    "RiskFlag",
    "TariffExtractorProtocol",
    "analyze_tariff_pair",
    "calculate_annual_cost_impact",
    "compare_tariffs",
    "evaluate_risk_rules",
    "format_report_summary",
    "normalize_arbeitspreis_brutto_ct",
    "normalize_bonus_brutto_eur",
    "normalize_grundpreis_brutto_eur_year",
    "normalize_plain_number",
]
