"""End-to-end Contour 1 workflow comparing two Austrian tariff PDF versions."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol

from pydantic import BaseModel

from tariflens.extraction.evidence_verifier import verify_extraction
from tariflens.extraction.schemas import TariffExtraction
from tariflens.ingestion.cache import DocumentCache
from tariflens.ingestion.models import ParsedDocument
from tariflens.ingestion.pdf_parser import parse_pdf
from tariflens.pipeline.cost_impact import AnnualCostImpact, calculate_annual_cost_impact
from tariflens.pipeline.diff import FieldDiff, compare_tariffs
from tariflens.pipeline.rules import RiskFlag, evaluate_risk_rules


class TariffExtractorProtocol(Protocol):
    """Minimal interface shared by RegexTariffExtractor and LLMTariffExtractor."""

    def extract(self, doc: ParsedDocument) -> TariffExtraction: ...


class ComparisonReport(BaseModel):
    """Full Contour 1 comparison output ready for human review or API response."""

    v1_path: str
    v2_path: str
    v1_cache_hit: bool
    v2_cache_hit: bool
    v1_extraction: TariffExtraction
    v2_extraction: TariffExtraction
    diffs: list[FieldDiff]
    risk_flags: list[RiskFlag]
    cost_impact: AnnualCostImpact
    has_changes: bool


def analyze_tariff_pair(
    pdf_v1: str | Path,
    pdf_v2: str | Path,
    extractor: TariffExtractorProtocol,
    annual_consumption_kwh: float = 3500.0,
    vat_rate: float = 0.20,
    cache: DocumentCache | None = None,
) -> ComparisonReport:
    """Parse, extract, verify, diff, evaluate risk rules, and calculate annual cost impact."""
    doc_v1 = parse_pdf(pdf_v1, cache=cache, enable_cache=cache is not None)
    doc_v2 = parse_pdf(pdf_v2, cache=cache, enable_cache=cache is not None)

    ext_v1 = verify_extraction(extractor.extract(doc_v1), doc_v1)
    ext_v2 = verify_extraction(extractor.extract(doc_v2), doc_v2)

    diffs = compare_tariffs(ext_v1, ext_v2, vat_rate=vat_rate)
    risk_flags = evaluate_risk_rules(diffs, ext_v1, ext_v2)
    cost_impact = calculate_annual_cost_impact(
        ext_v1,
        ext_v2,
        annual_consumption_kwh=annual_consumption_kwh,
        vat_rate=vat_rate,
        risk_flags=risk_flags,
    )
    has_changes = any(d.changed for d in diffs)

    return ComparisonReport(
        v1_path=doc_v1.source_path,
        v2_path=doc_v2.source_path,
        v1_cache_hit=doc_v1.cache_hit,
        v2_cache_hit=doc_v2.cache_hit,
        v1_extraction=ext_v1,
        v2_extraction=ext_v2,
        diffs=diffs,
        risk_flags=risk_flags,
        cost_impact=cost_impact,
        has_changes=has_changes,
    )


def format_report_summary(report: ComparisonReport) -> str:
    """Format a concise human-readable report for CLI output or review logs."""
    ci = report.cost_impact
    lines = [
        (
            f"TarifLens Comparison Report (AT, {ci.vat_rate * 100:.0f}% USt, "
            f"Jahresverbrauch: {ci.annual_consumption_kwh:,.0f} kWh)"
        ),
        f"  V1: {Path(report.v1_path).name} (cache_hit={report.v1_cache_hit})",
        f"  V2: {Path(report.v2_path).name} (cache_hit={report.v2_cache_hit})",
        (
            f"  Changes detected: {report.has_changes} | "
            f"Prüfung erforderlich: {ci.pruefung_erforderlich}"
        ),
        "  Normalized Field Diffs:",
    ]
    for d in report.diffs:
        marker = "Δ" if d.changed else "="
        if d.requires_review:
            marker = "!"
        lines.append(
            f"    [{marker}] {d.field_name:28s} | V1={d.v1_value} | V2={d.v2_value} | "
            f"delta={d.delta_abs} ({d.unit_normalized})"
        )

    if ci.is_complete:
        lines.append("  Annual Cost Impact (EUR brutto):")
        lines.append(
            f"    1. Jahr:   V1={ci.v1.total_first_year_eur:.2f} € -> "
            f"V2={ci.v2.total_first_year_eur:.2f} € "
            f"(Δ {ci.delta_first_year_eur:+.2f} €, {ci.delta_first_year_pct:+.1f}%)"
        )
        lines.append(
            f"    Recurring: V1={ci.v1.total_recurring_year_eur:.2f} € -> "
            f"V2={ci.v2.total_recurring_year_eur:.2f} € "
            f"(Δ {ci.delta_recurring_eur:+.2f} €, {ci.delta_recurring_pct:+.1f}%)"
        )

    if report.risk_flags:
        lines.append("  Risk Flags:")
        for flag in report.risk_flags:
            lines.append(f"    - [{flag.severity.upper()}] {flag.code}: {flag.message}")
    return "\n".join(lines)
