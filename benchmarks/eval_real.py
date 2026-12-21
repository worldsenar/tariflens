"""Holdout evaluation runner for real Austrian Preisblatt PDFs (Regex vs. LLM)."""

from __future__ import annotations

import argparse
import json
import math
import time
import uuid
from collections import Counter
from pathlib import Path
from typing import Any

from tariflens.config import settings
from tariflens.extraction import (
    TARIFF_FIELD_NAMES,
    ExtractedField,
    FieldStatus,
    LLMTariffExtractor,
    RegexTariffExtractor,
    TariffExtraction,
    TaxBasis,
    verify_extraction,
)
from tariflens.ingestion import parse_pdf
from tariflens.pipeline.normalizer import (
    normalize_arbeitspreis_brutto_ct,
    normalize_bonus_brutto_eur,
    normalize_grundpreis_brutto_eur_year,
    normalize_plain_number,
)
from tariflens.storage import JsonlMetricsLogger, MetricLogEntry, TarifLensRepository

L4_HOURLY_USD = 0.80
REAL_PDFS_DIR = Path("datasets/real_pdfs")


def _percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = math.ceil((pct / 100.0) * len(ordered)) - 1
    idx = max(0, min(len(ordered) - 1, idx))
    return round(ordered[idx], 2)


def _gt_to_extracted_field(gt_field: dict[str, Any]) -> ExtractedField:
    return ExtractedField(
        value=gt_field.get("value"),
        unit=gt_field.get("unit"),
        tax_basis=TaxBasis(gt_field.get("tax_basis", "unknown")),
        status=FieldStatus(gt_field.get("status", "not_present")),
    )


def _normalized_value(field_name: str, field: ExtractedField, vat_rate: float) -> float | None:
    if field_name == "arbeitspreis":
        val, _ = normalize_arbeitspreis_brutto_ct(field, vat_rate)
        return val
    if field_name == "grundpreis":
        val, _ = normalize_grundpreis_brutto_eur_year(field, vat_rate)
        return val
    if field_name == "neukundenbonus":
        val, _ = normalize_bonus_brutto_eur(field, vat_rate)
        return val
    val = normalize_plain_number(field)
    if val is None:
        return None
    if field_name == "kuendigungsfrist_wochen":
        unit = (field.unit or "Wochen").lower()
        if "monat" in unit:
            return round(val * 4.0, 4)
        if "tag" in unit:
            return round(val / 7.0, 4)
    return val


def evaluate_real_field(
    field_name: str,
    gt_field: dict[str, Any],
    pred: ExtractedField,
    vat_rate: float = 0.20,
    tolerance: float = 0.05,
) -> tuple[bool, bool, str | None]:
    """Return (strict_ok, value_ok, failure_reason) for a real-PDF field prediction.

    - ``strict_ok`` requires correct value/tax basis AND ``status == verified`` (or exact
      status match for ``not_present`` / ``ambiguous``).
    - ``value_ok`` counts a correct numeric value + tax basis even if the independent
      Evidence Verifier downgraded the field to ``needs_review`` due to multi-line layout.
    """
    gt_status = gt_field.get("status", "not_present")

    if gt_status == "not_present":
        if pred.status == FieldStatus.NOT_PRESENT:
            return True, True, None
        return False, False, "false_positive_on_missing"

    if gt_status == "ambiguous":
        if pred.status in {FieldStatus.AMBIGUOUS, FieldStatus.NEEDS_REVIEW}:
            return True, True, None
        return False, False, "missed_ambiguous"

    if pred.status == FieldStatus.NOT_PRESENT:
        return False, False, "missed_present_field"
    if pred.status == FieldStatus.EXTRACTION_FAILED:
        return False, False, "extraction_failed"

    gt_obj = _gt_to_extracted_field(gt_field)
    gt_norm = _normalized_value(field_name, gt_obj, vat_rate)
    pred_norm = _normalized_value(field_name, pred, vat_rate)
    if gt_norm is None or pred_norm is None:
        return False, False, "missing_numeric_value"

    if field_name in {"arbeitspreis", "grundpreis", "neukundenbonus"}:
        accept_both = bool(gt_field.get("accept_both_tax_bases", False))
        if accept_both:
            if pred.tax_basis not in {TaxBasis.BRUTTO, TaxBasis.NETTO}:
                return False, False, "tax_basis_unknown"
        else:
            gt_tax = gt_obj.tax_basis
            if gt_tax in {TaxBasis.BRUTTO, TaxBasis.NETTO} and pred.tax_basis != gt_tax:
                return False, False, "tax_basis_mismatch"

    # Relative fallback for Vienna documents with 7% Gebrauchsabgabe on top of 20% USt
    # (effective multiplier 1.284 vs 1.200 when netto is normalized with standard 20% USt).
    is_numeric_match = abs(pred_norm - gt_norm) <= tolerance
    if (
        not is_numeric_match
        and field_name in {"arbeitspreis", "grundpreis"}
        and bool(gt_field.get("accept_both_tax_bases", False))
        and pred.tax_basis == TaxBasis.NETTO
    ):
        raw_pred = pred.numeric_value()
        if raw_pred is not None:
            if field_name == "grundpreis" and "monat" in (pred.unit or "").lower():
                raw_pred *= 12.0
            # Check exact Gebrauchsabgabe (7% + 20% USt = 1.284) match.
            if abs(raw_pred * 1.07 * (1.0 + vat_rate) - gt_norm) <= tolerance:
                is_numeric_match = True

    if not is_numeric_match:
        return False, False, "value_mismatch"

    if pred.status == FieldStatus.AMBIGUOUS:
        return False, False, "false_ambiguous_flag"
    if pred.status == FieldStatus.NEEDS_REVIEW:
        return False, True, "correct_value_needs_review"

    return True, True, None


def run_real_evaluation(
    extractor_kind: str = "regex",
    real_dir: Path = REAL_PDFS_DIR,
    base_url: str | None = None,
    api_key: str | None = None,
    model: str | None = None,
    db_url: str | None = None,
    jsonl_path: str | Path | None = None,
    limit: int | None = None,
    vat_rate: float = 0.20,
) -> dict[str, Any]:
    """Run holdout evaluation on real Austrian Preisblatt PDFs and return summary metrics."""
    manifest_path = real_dir / "manifest.json"
    if not manifest_path.is_file():
        raise FileNotFoundError(f"Real PDFs manifest not found: {manifest_path}")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    documents = manifest["documents"]
    if limit is not None:
        documents = documents[:limit]

    if extractor_kind == "regex":
        extractor: RegexTariffExtractor | LLMTariffExtractor = RegexTariffExtractor()
        extractor_name = extractor.name
        prompt_version: str | None = None
        model_label = extractor.name
    elif extractor_kind == "llm":
        extractor = LLMTariffExtractor(
            base_url=base_url or settings.llm_base_url,
            api_key=api_key or settings.llm_api_key,
            model=model or settings.llm_model,
        )
        extractor_name = f"llm:{extractor.model}"
        prompt_version = extractor.prompt_version
        model_label = extractor.model
    else:
        raise ValueError(f"Unsupported extractor_kind: {extractor_kind}")

    repo = TarifLensRepository(db_url or settings.database_url)
    repo.init_db()
    logger = JsonlMetricsLogger(jsonl_path or settings.log_jsonl_path)

    run_id = repo.start_benchmark_run(
        run_name=f"real_holdout_{extractor_kind}_{uuid.uuid4().hex[:8]}",
        extractor_name=extractor_name,
        dataset_name=manifest.get("dataset_name", "real_at_holdout_v1"),
    )

    total_fields = 0
    strict_correct = 0
    value_correct = 0

    by_field_total: Counter[str] = Counter()
    by_field_strict: Counter[str] = Counter()
    by_field_value: Counter[str] = Counter()

    by_supplier_total: Counter[str] = Counter()
    by_supplier_strict: Counter[str] = Counter()
    by_supplier_value: Counter[str] = Counter()

    status_counts: Counter[str] = Counter()
    np_tp = np_fp = np_fn = 0
    amb_total = amb_caught = 0

    latencies_ms: list[float] = []
    ttfts_ms: list[float] = []
    total_input_tokens = 0
    total_cached_tokens = 0
    total_output_tokens = 0

    errors: list[dict[str, Any]] = []
    error_counts: Counter[str] = Counter()
    per_document: list[dict[str, Any]] = []

    for doc_meta in documents:
        pdf_path = real_dir / doc_meta["pdf_file"]
        parsed = parse_pdf(pdf_path, cache=None, enable_cache=False)

        t0 = time.perf_counter()
        if isinstance(extractor, LLMTariffExtractor):
            extraction, metrics = extractor.extract_with_metrics(parsed)
            latency_ms = metrics.total_latency_ms
            ttft_ms = metrics.ttft_ms
            in_tok = metrics.prompt_tokens
            cached_tok = metrics.cached_tokens
            out_tok = metrics.completion_tokens
            tps = metrics.tokens_per_second
            val_status = metrics.validation_status
            err_type = "extraction_failed" if val_status == "extraction_failed" else None
        else:
            raw_ext: TariffExtraction = extractor.extract(parsed)
            extraction = verify_extraction(raw_ext, parsed)
            latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            ttft_ms = latency_ms
            in_tok = cached_tok = out_tok = 0
            tps = 0.0
            val_status = "ok"
            err_type = None

        latencies_ms.append(latency_ms)
        ttfts_ms.append(ttft_ms)
        total_input_tokens += in_tok
        total_cached_tokens += cached_tok
        total_output_tokens += out_tok

        entry = MetricLogEntry(
            request_id=f"real_{doc_meta['doc_id']}_{uuid.uuid4().hex[:6]}",
            model=model_label,
            prompt_version=prompt_version,
            input_tokens=in_tok,
            cached_tokens=cached_tok,
            output_tokens=out_tok,
            ttft_ms=ttft_ms,
            total_latency_ms=latency_ms,
            tokens_per_second=tps,
            validation_status=val_status,
            error_type=err_type,
        )
        logger.log(entry)
        repo.save_inference_metric(entry, benchmark_run_id=run_id)

        ver_id = repo.save_document_version(
            parsed,
            version_label="real",
            supplier=doc_meta.get("supplier"),
            tariff_name=doc_meta.get("tariff_name"),
            valid_from=doc_meta.get("valid_from"),
            market="AT",
        )
        repo.save_extraction(
            ver_id,
            extractor_name=extractor_name,
            extraction=extraction,
            prompt_version=prompt_version,
        )

        supplier = doc_meta["supplier"]
        doc_strict = 0
        doc_val = 0
        doc_total = 0

        for fname in TARIFF_FIELD_NAMES:
            gt_f = doc_meta["fields"][fname]
            pred_f: ExtractedField = getattr(extraction, fname)

            total_fields += 1
            doc_total += 1
            by_field_total[fname] += 1
            by_supplier_total[supplier] += 1
            status_counts[pred_f.status.value] += 1

            gt_is_np = gt_f.get("status") == "not_present"
            pred_is_np = pred_f.status == FieldStatus.NOT_PRESENT
            if gt_is_np and pred_is_np:
                np_tp += 1
            elif (not gt_is_np) and pred_is_np:
                np_fp += 1
            elif gt_is_np and (not pred_is_np):
                np_fn += 1

            if gt_f.get("status") == "ambiguous":
                amb_total += 1
                if pred_f.status in {FieldStatus.AMBIGUOUS, FieldStatus.NEEDS_REVIEW}:
                    amb_caught += 1

            strict_ok, val_ok, reason = evaluate_real_field(fname, gt_f, pred_f, vat_rate=vat_rate)
            if strict_ok:
                strict_correct += 1
                doc_strict += 1
                by_field_strict[fname] += 1
                by_supplier_strict[supplier] += 1
            if val_ok:
                value_correct += 1
                doc_val += 1
                by_field_value[fname] += 1
                by_supplier_value[supplier] += 1

            if not strict_ok:
                reason_code = reason or "unknown"
                error_counts[reason_code] += 1
                errors.append(
                    {
                        "doc_id": doc_meta["doc_id"],
                        "supplier": supplier,
                        "tariff_name": doc_meta.get("tariff_name"),
                        "field_name": fname,
                        "expected": gt_f,
                        "predicted": {
                            "value": pred_f.value,
                            "unit": pred_f.unit,
                            "tax_basis": pred_f.tax_basis.value,
                            "source_page": pred_f.source_page,
                            "status": pred_f.status.value,
                            "verification_note": pred_f.verification_note,
                        },
                        "reason": reason_code,
                    }
                )

        per_document.append(
            {
                "doc_id": doc_meta["doc_id"],
                "supplier": supplier,
                "tariff_name": doc_meta.get("tariff_name"),
                "pricing_model": doc_meta.get("pricing_model"),
                "pages": parsed.num_pages,
                "field_count": doc_total,
                "strict_correct": doc_strict,
                "value_correct": doc_val,
                "strict_accuracy": round(doc_strict / doc_total, 4) if doc_total else 0.0,
                "value_accuracy": round(doc_val / doc_total, 4) if doc_total else 0.0,
                "latency_ms": latency_ms,
                "validation_status": val_status,
            }
        )

    doc_count = len(documents)
    np_prec = np_tp / (np_tp + np_fp) if (np_tp + np_fp) else 0.0
    np_rec = np_tp / (np_tp + np_fn) if (np_tp + np_fn) else 0.0
    np_f1 = (2 * np_prec * np_rec / (np_prec + np_rec)) if (np_prec + np_rec) else 0.0

    avg_latency_ms = round(sum(latencies_ms) / len(latencies_ms), 2) if latencies_ms else 0.0
    if extractor_kind == "regex":
        est_cost_1000 = 0.0
    else:
        est_hours_1000 = (avg_latency_ms / 1000.0) * 1000.0 / 3600.0
        est_cost_1000 = round(est_hours_1000 * L4_HOURLY_USD, 3)

    cached_ratio = (
        round(total_cached_tokens / total_input_tokens, 4) if total_input_tokens else 0.0
    )

    summary: dict[str, Any] = {
        "benchmark_run_id": run_id,
        "dataset_name": manifest.get("dataset_name", "real_at_holdout_v1"),
        "extractor_kind": extractor_kind,
        "extractor_name": extractor_name,
        "prompt_version": prompt_version,
        "market": "AT",
        "vat_rate": vat_rate,
        "doc_count": doc_count,
        "field_count": total_fields,
        "field_accuracy": round(strict_correct / total_fields, 4) if total_fields else 0.0,
        "value_accuracy_incl_review": (
            round(value_correct / total_fields, 4) if total_fields else 0.0
        ),
        "missing_field_precision": round(np_prec, 4),
        "missing_field_recall": round(np_rec, 4),
        "missing_field_f1": round(np_f1, 4),
        "ambiguous_total": amb_total,
        "ambiguous_detected": amb_caught,
        "ambiguous_detection_rate": round(amb_caught / amb_total, 4) if amb_total else 0.0,
        "verified_rate": (
            round(status_counts["verified"] / total_fields, 4) if total_fields else 0.0
        ),
        "needs_review_rate": (
            round(status_counts["needs_review"] / total_fields, 4) if total_fields else 0.0
        ),
        "ambiguous_rate": (
            round(status_counts["ambiguous"] / total_fields, 4) if total_fields else 0.0
        ),
        "not_present_rate": (
            round(status_counts["not_present"] / total_fields, 4) if total_fields else 0.0
        ),
        "extraction_failed_rate": (
            round(status_counts["extraction_failed"] / total_fields, 4) if total_fields else 0.0
        ),
        "avg_latency_ms": avg_latency_ms,
        "p50_latency_ms": _percentile(latencies_ms, 50),
        "p95_latency_ms": _percentile(latencies_ms, 95),
        "avg_ttft_ms": round(sum(ttfts_ms) / len(ttfts_ms), 2) if ttfts_ms else 0.0,
        "total_input_tokens": total_input_tokens,
        "total_cached_tokens": total_cached_tokens,
        "cached_token_ratio": cached_ratio,
        "total_output_tokens": total_output_tokens,
        "estimated_cost_per_1000_docs_usd": est_cost_1000,
        "accuracy_by_field": {
            fname: round(by_field_strict[fname] / by_field_total[fname], 4)
            if by_field_total[fname]
            else 0.0
            for fname in TARIFF_FIELD_NAMES
        },
        "value_accuracy_by_field": {
            fname: round(by_field_value[fname] / by_field_total[fname], 4)
            if by_field_total[fname]
            else 0.0
            for fname in TARIFF_FIELD_NAMES
        },
        "accuracy_by_supplier": {
            sup: round(by_supplier_strict[sup] / by_supplier_total[sup], 4)
            if by_supplier_total[sup]
            else 0.0
            for sup in sorted(by_supplier_total.keys())
        },
        "value_accuracy_by_supplier": {
            sup: round(by_supplier_value[sup] / by_supplier_total[sup], 4)
            if by_supplier_total[sup]
            else 0.0
            for sup in sorted(by_supplier_total.keys())
        },
        "per_document": per_document,
        "error_reason_counts": dict(error_counts.most_common()),
        "error_count": len(errors),
        "errors": errors,
    }

    repo.finish_benchmark_run(run_id, summary)
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Evaluate extractors on holdout real Austrian Preisblatt PDFs."
    )
    parser.add_argument("--extractor", choices=["regex", "llm"], default="regex")
    parser.add_argument("--real-dir", default=str(REAL_PDFS_DIR))
    parser.add_argument("--base-url", default=None)
    parser.add_argument("--api-key", default=None)
    parser.add_argument("--model", default=None)
    parser.add_argument("--db-url", default=None)
    parser.add_argument("--jsonl-path", default=None)
    parser.add_argument("--output", default=None)
    parser.add_argument("--limit", type=int, default=None)
    args = parser.parse_args()

    summary = run_real_evaluation(
        extractor_kind=args.extractor,
        real_dir=Path(args.real_dir),
        base_url=args.base_url,
        api_key=args.api_key,
        model=args.model,
        db_url=args.db_url,
        jsonl_path=args.jsonl_path,
        limit=args.limit,
    )

    out_path = Path(args.output or f"benchmarks/reports/real_pdfs_{args.extractor}.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"Saved real-PDF holdout report -> {out_path}")
    print(
        f"  Extractor: {summary['extractor_name']} | Docs: {summary['doc_count']} | "
        f"Fields: {summary['field_count']}"
    )
    print(
        f"  Strict Accuracy: {summary['field_accuracy'] * 100:.1f}% | "
        f"Value Accuracy (incl. needs_review): {summary['value_accuracy_incl_review'] * 100:.1f}%"
    )
    print(
        f"  not_present F1: {summary['missing_field_f1'] * 100:.1f}% | "
        f"Ambiguous Det: {summary['ambiguous_detection_rate'] * 100:.1f}% "
        f"({summary['ambiguous_detected']}/{summary['ambiguous_total']})"
    )
    print(
        f"  Latency P50/P95: {summary['p50_latency_ms']:.1f} / {summary['p95_latency_ms']:.1f} ms | "
        f"Est. cost/1000 docs: ${summary['estimated_cost_per_1000_docs_usd']:.2f}"
    )


if __name__ == "__main__":
    main()
