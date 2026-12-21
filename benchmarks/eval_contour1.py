"""Contour 1 evaluation runner (Regex Baseline vs. LLM) on the Austrian dataset."""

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
from tariflens.pipeline import (
    ComparisonReport,
    calculate_annual_cost_impact,
    compare_tariffs,
    evaluate_risk_rules,
)
from tariflens.pipeline.normalizer import (
    normalize_arbeitspreis_brutto_ct,
    normalize_bonus_brutto_eur,
    normalize_grundpreis_brutto_eur_year,
    normalize_plain_number,
)
from tariflens.storage import JsonlMetricsLogger, MetricLogEntry, TarifLensRepository

L4_HOURLY_USD = 0.80
DATASETS_DIR = Path("datasets")


def _percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = math.ceil((pct / 100.0) * len(ordered)) - 1
    idx = max(0, min(len(ordered) - 1, idx))
    return round(ordered[idx], 2)


def _gt_to_extracted_field(gt_field: dict[str, Any]) -> ExtractedField:
    status_str = gt_field.get("status", "not_present")
    tax_str = gt_field.get("tax_basis", "unknown")
    return ExtractedField(
        value=gt_field.get("value"),
        unit=gt_field.get("unit"),
        tax_basis=TaxBasis(tax_str),
        status=FieldStatus(status_str),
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
    return normalize_plain_number(field)


def evaluate_field(
    field_name: str,
    gt_field: dict[str, Any],
    pred: ExtractedField,
    vat_rate: float = 0.20,
    tolerance: float = 0.02,
) -> tuple[bool, str | None]:
    """Return (is_correct, failure_reason) for a single field prediction vs ground truth."""
    gt_status = gt_field.get("status", "not_present")

    if gt_status == "not_present":
        if pred.status == FieldStatus.NOT_PRESENT:
            return True, None
        return False, "false_positive_on_missing"

    if gt_status == "ambiguous":
        if pred.status in {FieldStatus.AMBIGUOUS, FieldStatus.NEEDS_REVIEW}:
            return True, None
        return False, "missed_ambiguous"

    # Ground truth expects a verified present value.
    if pred.status == FieldStatus.NOT_PRESENT:
        return False, "missed_present_field"
    if pred.status == FieldStatus.EXTRACTION_FAILED:
        return False, "extraction_failed"

    gt_obj = _gt_to_extracted_field(gt_field)
    gt_norm = _normalized_value(field_name, gt_obj, vat_rate)
    pred_norm = _normalized_value(field_name, pred, vat_rate)
    if gt_norm is None or pred_norm is None:
        return False, "missing_numeric_value"

    if field_name in {"arbeitspreis", "grundpreis", "neukundenbonus"}:
        gt_tax = gt_obj.tax_basis
        if gt_tax in {TaxBasis.BRUTTO, TaxBasis.NETTO} and pred.tax_basis != gt_tax:
            return False, "tax_basis_mismatch"

    if abs(pred_norm - gt_norm) > tolerance:
        return False, "value_mismatch"

    if pred.status in {FieldStatus.AMBIGUOUS, FieldStatus.NEEDS_REVIEW}:
        return False, "false_review_flag"

    return True, None


def run_evaluation(
    extractor_kind: str = "regex",
    datasets_dir: Path = DATASETS_DIR,
    base_url: str | None = None,
    api_key: str | None = None,
    model: str | None = None,
    db_url: str | None = None,
    jsonl_path: str | Path | None = None,
    limit: int | None = None,
    annual_consumption_kwh: float = 3500.0,
    vat_rate: float = 0.20,
) -> dict[str, Any]:
    """Run Contour 1 evaluation on the synthetic Austrian dataset and return metrics."""
    manifest_path = datasets_dir / "ground_truth" / "manifest.json"
    if not manifest_path.is_file():
        raise FileNotFoundError(
            f"Manifest not found: {manifest_path}. Run datasets.generator.generate first."
        )

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    pairs = manifest["pairs"]
    if limit is not None:
        pairs = pairs[:limit]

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
        run_name=f"contour1_{extractor_kind}_{uuid.uuid4().hex[:8]}",
        extractor_name=extractor_name,
        dataset_name="synthetic_at_v1",
    )

    total_fields = 0
    correct_fields = 0
    by_field_total: Counter[str] = Counter()
    by_field_correct: Counter[str] = Counter()
    by_tpl_total: Counter[str] = Counter()
    by_tpl_correct: Counter[str] = Counter()

    np_tp = np_fp = np_fn = 0
    amb_total = amb_caught = 0

    zero_diff_total = zero_diff_correct = 0
    change_det_correct = 0
    missed_material_changes = 0
    auto_processed = 0
    needs_review_pairs = 0

    latencies_ms: list[float] = []
    ttfts_ms: list[float] = []
    total_input_tokens = 0
    total_cached_tokens = 0
    total_output_tokens = 0

    errors: list[dict[str, Any]] = []
    error_counts: Counter[str] = Counter()

    def process_version(
        pdf_rel: str,
        gt_version: dict[str, Any],
        version_label: str,
    ) -> tuple[TariffExtraction, int]:
        nonlocal total_fields, correct_fields, np_tp, np_fp, np_fn, amb_total, amb_caught
        nonlocal total_input_tokens, total_cached_tokens, total_output_tokens

        pdf_path = datasets_dir / pdf_rel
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
            raw_ext = extractor.extract(parsed)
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
            request_id=f"{gt_version['doc_id']}_{uuid.uuid4().hex[:6]}",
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
            version_label=version_label,
            supplier=gt_version.get("supplier"),
            tariff_name=gt_version.get("tariff_name"),
            valid_from=gt_version.get("valid_from"),
            market="AT",
        )
        ext_id = repo.save_extraction(
            ver_id,
            extractor_name=extractor_name,
            extraction=extraction,
            prompt_version=prompt_version,
        )

        template = gt_version["template"]
        gt_fields = gt_version["fields"]
        for fname in TARIFF_FIELD_NAMES:
            gt_f = gt_fields[fname]
            pred_f: ExtractedField = getattr(extraction, fname)

            total_fields += 1
            by_field_total[fname] += 1
            by_tpl_total[template] += 1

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

            ok, reason = evaluate_field(fname, gt_f, pred_f, vat_rate=vat_rate)
            if ok:
                correct_fields += 1
                by_field_correct[fname] += 1
                by_tpl_correct[template] += 1
            else:
                reason_code = reason or "unknown"
                error_counts[reason_code] += 1
                errors.append(
                    {
                        "doc_id": gt_version["doc_id"],
                        "template": template,
                        "field_name": fname,
                        "expected": gt_f,
                        "predicted": {
                            "value": pred_f.value,
                            "unit": pred_f.unit,
                            "tax_basis": pred_f.tax_basis.value,
                            "status": pred_f.status.value,
                            "verification_note": pred_f.verification_note,
                        },
                        "reason": reason_code,
                    }
                )

        return extraction, ext_id

    for pair_meta in pairs:
        gt_path = datasets_dir / pair_meta["ground_truth"]
        gt_pair = json.loads(gt_path.read_text(encoding="utf-8"))

        ext_v1, ext_v1_id = process_version(
            gt_pair["v1"]["pdf_file"], gt_pair["v1"]["expected"], "v1"
        )
        ext_v2, ext_v2_id = process_version(
            gt_pair["v2"]["pdf_file"], gt_pair["v2"]["expected"], "v2"
        )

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

        report = ComparisonReport(
            v1_path=str(datasets_dir / gt_pair["v1"]["pdf_file"]),
            v2_path=str(datasets_dir / gt_pair["v2"]["pdf_file"]),
            v1_cache_hit=False,
            v2_cache_hit=False,
            v1_extraction=ext_v1,
            v2_extraction=ext_v2,
            diffs=diffs,
            risk_flags=risk_flags,
            cost_impact=cost_impact,
            has_changes=has_changes,
        )
        repo.save_comparison(gt_pair["pair_id"], ext_v1_id, ext_v2_id, report)

        expected_zero = bool(gt_pair["expected_zero_diff"])
        if expected_zero:
            zero_diff_total += 1
            if not has_changes:
                zero_diff_correct += 1
        if has_changes == (not expected_zero):
            change_det_correct += 1
        if (not expected_zero) and (not has_changes) and (not cost_impact.pruefung_erforderlich):
            missed_material_changes += 1

        if cost_impact.pruefung_erforderlich:
            needs_review_pairs += 1
        else:
            auto_processed += 1

    pair_count = len(pairs)
    doc_count = pair_count * 2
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
        "extractor_kind": extractor_kind,
        "extractor_name": extractor_name,
        "prompt_version": prompt_version,
        "market": "AT",
        "vat_rate": vat_rate,
        "pair_count": pair_count,
        "doc_count": doc_count,
        "field_count": total_fields,
        "field_accuracy": round(correct_fields / total_fields, 4) if total_fields else 0.0,
        "missing_field_precision": round(np_prec, 4),
        "missing_field_recall": round(np_rec, 4),
        "missing_field_f1": round(np_f1, 4),
        "ambiguous_total": amb_total,
        "ambiguous_detected": amb_caught,
        "ambiguous_detection_rate": round(amb_caught / amb_total, 4) if amb_total else 0.0,
        "zero_diff_total": zero_diff_total,
        "zero_diff_correct": zero_diff_correct,
        "zero_diff_accuracy": (
            round(zero_diff_correct / zero_diff_total, 4) if zero_diff_total else 0.0
        ),
        "change_detection_accuracy": (
            round(change_det_correct / pair_count, 4) if pair_count else 0.0
        ),
        "missed_material_changes": missed_material_changes,
        "auto_processed_rate": round(auto_processed / pair_count, 4) if pair_count else 0.0,
        "needs_review_rate": round(needs_review_pairs / pair_count, 4) if pair_count else 0.0,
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
            fname: round(by_field_correct[fname] / by_field_total[fname], 4)
            if by_field_total[fname]
            else 0.0
            for fname in TARIFF_FIELD_NAMES
        },
        "accuracy_by_template": {
            tpl: round(by_tpl_correct[tpl] / by_tpl_total[tpl], 4) if by_tpl_total[tpl] else 0.0
            for tpl in sorted(by_tpl_total.keys())
        },
        "error_reason_counts": dict(error_counts.most_common()),
        "error_count": len(errors),
        "sample_errors": errors[:25],
    }

    repo.finish_benchmark_run(run_id, summary)
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate Contour 1 extractors on AT dataset.")
    parser.add_argument("--extractor", choices=["regex", "llm"], default="regex")
    parser.add_argument("--datasets-dir", default=str(DATASETS_DIR))
    parser.add_argument("--base-url", default=None)
    parser.add_argument("--api-key", default=None)
    parser.add_argument("--model", default=None)
    parser.add_argument("--db-url", default=None)
    parser.add_argument("--jsonl-path", default=None)
    parser.add_argument("--output", default=None)
    parser.add_argument("--limit", type=int, default=None)
    args = parser.parse_args()

    summary = run_evaluation(
        extractor_kind=args.extractor,
        datasets_dir=Path(args.datasets_dir),
        base_url=args.base_url,
        api_key=args.api_key,
        model=args.model,
        db_url=args.db_url,
        jsonl_path=args.jsonl_path,
        limit=args.limit,
    )

    out_path = Path(args.output or f"benchmarks/reports/contour1_{args.extractor}.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"Saved evaluation report -> {out_path}")
    print(
        f"  Extractor: {summary['extractor_name']} | Docs: {summary['doc_count']} | "
        f"Fields: {summary['field_count']}"
    )
    print(
        f"  Field Accuracy: {summary['field_accuracy'] * 100:.1f}% | "
        f"not_present F1: {summary['missing_field_f1'] * 100:.1f}% | "
        f"Ambiguous Det: {summary['ambiguous_detection_rate'] * 100:.1f}%"
    )
    print(
        f"  Change Det: {summary['change_detection_accuracy'] * 100:.1f}% | "
        f"Zero-Diff: {summary['zero_diff_accuracy'] * 100:.1f}% | "
        f"Missed Material: {summary['missed_material_changes']}"
    )
    print(
        f"  Latency P50/P95: {summary['p50_latency_ms']:.1f} / {summary['p95_latency_ms']:.1f} ms | "
        f"Est. cost/1000 docs: ${summary['estimated_cost_per_1000_docs_usd']:.2f}"
    )


if __name__ == "__main__":
    main()
