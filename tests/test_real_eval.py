"""Tests for the real Austrian Preisblatt PDF holdout dataset and evaluation pipeline."""

import hashlib
import json
from pathlib import Path

from benchmarks.eval_real import evaluate_real_field, run_real_evaluation
from benchmarks.report_real import generate_real_report
from tariflens.extraction import TARIFF_FIELD_NAMES, ExtractedField, FieldStatus, TaxBasis
from tariflens.ingestion import parse_pdf


def test_real_pdfs_manifest_integrity() -> None:
    real_dir = Path("datasets/real_pdfs")
    manifest_path = real_dir / "manifest.json"
    assert manifest_path.is_file()

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    docs = manifest["documents"]
    assert 5 <= len(docs) <= 10

    seen_ids: set[str] = set()
    for doc_meta in docs:
        doc_id = doc_meta["doc_id"]
        assert doc_id not in seen_ids
        seen_ids.add(doc_id)

        pdf_path = real_dir / doc_meta["pdf_file"]
        assert pdf_path.is_file(), f"Missing PDF: {pdf_path}"

        actual_sha = hashlib.sha256(pdf_path.read_bytes()).hexdigest()
        assert actual_sha == doc_meta["sha256"], f"SHA-256 mismatch for {pdf_path}"

        parsed = parse_pdf(pdf_path, enable_cache=False)
        assert parsed.num_pages >= 1
        assert len(parsed.full_text.strip()) > 200

        fields = doc_meta["fields"]
        assert set(fields.keys()) == set(TARIFF_FIELD_NAMES)


def test_evaluate_real_field_cases() -> None:
    gt_dual = {
        "value": 24.432,
        "unit": "ct/kWh",
        "tax_basis": "brutto",
        "accept_both_tax_bases": True,
        "status": "verified",
    }

    # Exact brutto match (verified).
    strict_ok, val_ok, reason = evaluate_real_field(
        "arbeitspreis",
        gt_dual,
        ExtractedField(
            value=24.432,
            unit="ct/kWh",
            tax_basis=TaxBasis.BRUTTO,
            status=FieldStatus.VERIFIED,
        ),
    )
    assert (strict_ok, val_ok, reason) == (True, True, None)

    # Matching netto value normalized with 20% USt.
    strict_ok, val_ok, reason = evaluate_real_field(
        "arbeitspreis",
        gt_dual,
        ExtractedField(
            value=20.36,
            unit="ct/kWh",
            tax_basis=TaxBasis.NETTO,
            status=FieldStatus.VERIFIED,
        ),
    )
    assert (strict_ok, val_ok, reason) == (True, True, None)

    # Matching value downgraded to needs_review by Evidence Verifier.
    strict_ok, val_ok, reason = evaluate_real_field(
        "arbeitspreis",
        gt_dual,
        ExtractedField(
            value=24.432,
            unit="ct/kWh",
            tax_basis=TaxBasis.BRUTTO,
            status=FieldStatus.NEEDS_REVIEW,
        ),
    )
    assert (strict_ok, val_ok, reason) == (False, True, "correct_value_needs_review")

    # Unknown tax basis on dual-column table.
    strict_ok, val_ok, reason = evaluate_real_field(
        "arbeitspreis",
        gt_dual,
        ExtractedField(
            value=20.36,
            unit="ct/kWh",
            tax_basis=TaxBasis.UNKNOWN,
            status=FieldStatus.VERIFIED,
        ),
    )
    assert (strict_ok, val_ok, reason) == (False, False, "tax_basis_unknown")

    # Vienna Gebrauchsabgabe (7% + 20% USt = 1.284) netto normalization.
    gt_vienna = {
        "value": 39.0869,
        "unit": "ct/kWh",
        "tax_basis": "brutto",
        "accept_both_tax_bases": True,
        "status": "verified",
    }
    strict_ok, val_ok, reason = evaluate_real_field(
        "arbeitspreis",
        gt_vienna,
        ExtractedField(
            value=30.4415,
            unit="ct/kWh",
            tax_basis=TaxBasis.NETTO,
            status=FieldStatus.VERIFIED,
        ),
    )
    assert (strict_ok, val_ok, reason) == (True, True, None)

    # Ambiguous and not_present checks.
    gt_amb = {"value": None, "unit": "€/Jahr", "tax_basis": "brutto", "status": "ambiguous"}
    assert evaluate_real_field(
        "grundpreis", gt_amb, ExtractedField(status=FieldStatus.AMBIGUOUS)
    ) == (True, True, None)
    assert evaluate_real_field(
        "grundpreis", gt_amb, ExtractedField(value=79.33, status=FieldStatus.VERIFIED)
    ) == (False, False, "missed_ambiguous")

    gt_np = {"value": None, "unit": None, "tax_basis": "unknown", "status": "not_present"}
    assert evaluate_real_field(
        "neukundenbonus", gt_np, ExtractedField(status=FieldStatus.NOT_PRESENT)
    ) == (True, True, None)
    assert evaluate_real_field(
        "neukundenbonus", gt_np, ExtractedField(value=50.0, status=FieldStatus.VERIFIED)
    ) == (False, False, "false_positive_on_missing")


def test_run_real_evaluation_and_report_generation(tmp_path: Path) -> None:
    db_url = f"sqlite:///{tmp_path / 'real_eval.db'}"
    jsonl_path = tmp_path / "real_metrics.jsonl"

    summary = run_real_evaluation(
        extractor_kind="regex",
        db_url=db_url,
        jsonl_path=jsonl_path,
        limit=3,
    )
    assert summary["doc_count"] == 3
    assert summary["field_count"] == 21
    assert 0.0 <= summary["field_accuracy"] <= 1.0
    assert 0.0 <= summary["value_accuracy_incl_review"] <= 1.0
    assert jsonl_path.is_file()

    paths = generate_real_report(summary, output_dir=tmp_path / "reports")
    assert paths["report_md"].is_file()
    assert paths["supplier_chart"].is_file()
    assert paths["field_chart"].is_file()
    md = paths["report_md"].read_text(encoding="utf-8")
    assert "Real Austrian Preisblatt PDFs" in md
