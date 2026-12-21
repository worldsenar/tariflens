"""Deterministic business risk rules for Austrian electricity tariff changes."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

from tariflens.extraction.schemas import TariffExtraction
from tariflens.pipeline.diff import FieldDiff

Severity = Literal["info", "warning", "high"]


class RiskFlag(BaseModel):
    """Actionable risk or review flag derived from tariff differences."""

    code: str
    severity: Severity
    field_name: str | None = None
    message: str


def evaluate_risk_rules(
    diffs: list[FieldDiff],
    v1: TariffExtraction,
    v2: TariffExtraction,
) -> list[RiskFlag]:
    """Evaluate deterministic Austrian energy tariff risk rules."""
    flags: list[RiskFlag] = []
    by_name = {d.field_name: d for d in diffs}

    ap = by_name.get("arbeitspreis")
    if ap and ap.delta_abs is not None and ap.delta_abs > 0.01:
        flags.append(
            RiskFlag(
                code="ARBEITSPREIS_INCREASE",
                severity="high",
                field_name="arbeitspreis",
                message=(
                    f"Arbeitspreis steigt um +{ap.delta_abs:.2f} ct/kWh brutto "
                    f"({ap.delta_pct:+.1f}%)."
                    if ap.delta_pct is not None
                    else f"Arbeitspreis steigt um +{ap.delta_abs:.2f} ct/kWh brutto."
                ),
            )
        )

    gp = by_name.get("grundpreis")
    if gp and gp.delta_abs is not None and gp.delta_abs > 0.01:
        flags.append(
            RiskFlag(
                code="GRUNDPREIS_INCREASE",
                severity="warning",
                field_name="grundpreis",
                message=(
                    f"Grundpreis steigt um +{gp.delta_abs:.2f} €/Jahr brutto "
                    f"({gp.delta_pct:+.1f}%)."
                    if gp.delta_pct is not None
                    else f"Grundpreis steigt um +{gp.delta_abs:.2f} €/Jahr brutto."
                ),
            )
        )

    pg = by_name.get("preisgarantie_monate")
    if pg:
        if pg.v1_value is not None and pg.v2_value is None:
            flags.append(
                RiskFlag(
                    code="PREISGARANTIE_REMOVED",
                    severity="high",
                    field_name="preisgarantie_monate",
                    message=f"Preisgarantie ({pg.v1_value:.0f} Monate) wurde in V2 entfernt.",
                )
            )
        elif pg.delta_abs is not None and pg.delta_abs < -0.01:
            flags.append(
                RiskFlag(
                    code="PREISGARANTIE_SHORTENED",
                    severity="warning",
                    field_name="preisgarantie_monate",
                    message=(
                        f"Preisgarantie verkürzt von {pg.v1_value:.0f} auf "
                        f"{pg.v2_value:.0f} Monate."
                    ),
                )
            )

    mv = by_name.get("mindestvertragsdauer_monate")
    if mv:
        if mv.delta_abs is not None and mv.delta_abs > 0.01:
            flags.append(
                RiskFlag(
                    code="BINDUNGSFRIST_EXTENDED",
                    severity="warning",
                    field_name="mindestvertragsdauer_monate",
                    message=(
                        f"Bindungsfrist verlängert von {mv.v1_value:.0f} auf "
                        f"{mv.v2_value:.0f} Monate."
                    ),
                )
            )
        if mv.v2_value is not None and mv.v2_value > 12:
            flags.append(
                RiskFlag(
                    code="BINDUNGSFRIST_OVER_12M",
                    severity="high",
                    field_name="mindestvertragsdauer_monate",
                    message=(
                        f"Bindungsfrist beträgt {mv.v2_value:.0f} Monate "
                        "(> 12 Monate — rechtliche Prüfung gemäß ElWOG 2010 empfohlen)."
                    ),
                )
            )

    nb = by_name.get("neukundenbonus")
    if nb:
        v1_nb = nb.v1_value or 0.0
        v2_nb = nb.v2_value or 0.0
        if v2_nb + 0.01 < v1_nb:
            flags.append(
                RiskFlag(
                    code="BONUS_REDUCED",
                    severity="warning",
                    field_name="neukundenbonus",
                    message=f"Neukundenbonus reduziert von {v1_nb:.2f} € auf {v2_nb:.2f} €.",
                )
            )

    gm = by_name.get("gratismonate")
    if gm:
        v1_gm = gm.v1_value or 0.0
        v2_gm = gm.v2_value or 0.0
        if v2_gm + 0.01 < v1_gm:
            flags.append(
                RiskFlag(
                    code="GRATISMONATE_REDUCED",
                    severity="warning",
                    field_name="gratismonate",
                    message=f"Gratismonate reduziert von {v1_gm:.0f} auf {v2_gm:.0f}.",
                )
            )

    m1 = (v1.pricing_model or "").lower()
    m2 = (v2.pricing_model or "").lower()
    if "fix" in m1 and any(tok in m2 for tok in ("float", "öspi", "index")):
        flags.append(
            RiskFlag(
                code="PRICING_MODEL_CHANGED_TO_FLOAT",
                severity="high",
                field_name="pricing_model",
                message=(
                    f"Preismodellwechsel von '{v1.pricing_model}' auf '{v2.pricing_model}' "
                    "(erhöhtes Marktpreisrisiko)."
                ),
            )
        )

    review_fields = [d.field_name for d in diffs if d.requires_review]
    if review_fields:
        flags.append(
            RiskFlag(
                code="REVIEW_REQUIRED_BY_EVIDENCE",
                severity="high",
                field_name=None,
                message=(
                    "Manuelle Prüfung erforderlich für Felder mit unsicherer Quelle/Steuerbasis: "
                    + ", ".join(review_fields)
                ),
            )
        )

    return flags
