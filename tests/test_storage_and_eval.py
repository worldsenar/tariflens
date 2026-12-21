"""Tests for SQLite+SQLAlchemy storage, JSONL metrics logger, and Contour 1 evaluation."""

from pathlib import Path

from sqlalchemy import inspect

from benchmarks.eval_contour1 import run_evaluation
from benchmarks.report_contour1 import generate_report
from tariflens.extraction import RegexTariffExtractor
from tariflens.pipeline import analyze_tariff_pair
from tariflens.storage import JsonlMetricsLogger, MetricLogEntry, TarifLensRepository


def test_repository_creates_all_six_tables_and_persists_records(tmp_path: Path) -> None:
    db_path = tmp_path / "test.db"
    repo = TarifLensRepository(f"sqlite:///{db_path}")
    repo.init_db()

    table_names = set(inspect(repo.engine).get_table_names())
    assert table_names == {
        "documents",
        "document_versions",
        "extractions",
        "comparison_results",
        "benchmark_runs",
        "inference_metrics",
    }

    report = analyze_tariff_pair(
        "datasets/synthetic/at_pair_01_v1.pdf",
        "datasets/synthetic/at_pair_01_v2.pdf",
        extractor=RegexTariffExtractor(),
    )
    from tariflens.ingestion import parse_pdf

    d1 = parse_pdf("datasets/synthetic/at_pair_01_v1.pdf")
    d2 = parse_pdf("datasets/synthetic/at_pair_01_v2.pdf")
    v1_id = repo.save_document_version(d1, "v1", supplier="Wien Energie", tariff_name="Optima")
    v2_id = repo.save_document_version(d2, "v2", supplier="Wien Energie", tariff_name="Optima")
    e1_id = repo.save_extraction(v1_id, "regex-at-v1.0", report.v1_extraction)
    e2_id = repo.save_extraction(v2_id, "regex-at-v1.0", report.v2_extraction)
    cmp_id = repo.save_comparison("at_pair_01", e1_id, e2_id, report)
    assert cmp_id > 0

    run_id = repo.start_benchmark_run("unit_run", "regex-at-v1.0")
    entry = MetricLogEntry(
        request_id="req-1",
        model="regex-at-v1.0",
        total_latency_ms=12.5,
        validation_status="ok",
    )
    repo.save_inference_metric(entry, benchmark_run_id=run_id)
    repo.finish_benchmark_run(run_id, {"field_accuracy": 0.9})

    runs = repo.list_benchmark_runs()
    assert len(runs) == 1
    assert runs[0].completed_at is not None
    metrics = repo.get_inference_metrics(benchmark_run_id=run_id)
    assert len(metrics) == 1
    assert metrics[0].total_latency_ms == 12.5


def test_jsonl_metrics_logger_roundtrip_without_pii(tmp_path: Path) -> None:
    log_file = tmp_path / "logs" / "metrics.jsonl"
    logger = JsonlMetricsLogger(log_file)
    entry = MetricLogEntry(
        request_id="r-42",
        model="Qwen/Qwen3-4B-Instruct-2507",
        prompt_version="at-extract-v1.0",
        input_tokens=450,
        cached_tokens=320,
        output_tokens=180,
        ttft_ms=82.5,
        total_latency_ms=4200.0,
        tokens_per_second=43.2,
    )
    logger.log(entry)
    raw = log_file.read_text(encoding="utf-8")
    assert "source_text" not in raw
    loaded = logger.read_all()
    assert len(loaded) == 1
    assert loaded[0].cached_tokens == 320


def test_eval_contour1_and_report_generation(tmp_path: Path) -> None:
    db_url = f"sqlite:///{tmp_path / 'eval.db'}"
    jsonl_path = tmp_path / "eval_metrics.jsonl"
    summary = run_evaluation(
        extractor_kind="regex",
        db_url=db_url,
        jsonl_path=jsonl_path,
        limit=4,
    )
    assert summary["pair_count"] == 4
    assert summary["doc_count"] == 8
    assert summary["field_count"] == 56
    assert 0.0 <= summary["field_accuracy"] <= 1.0
    assert jsonl_path.is_file()

    paths = generate_report(summary, output_dir=tmp_path / "reports")
    assert paths["report_md"].is_file()
    assert paths["template_chart"].is_file()
    assert paths["field_chart"].is_file()
    md = paths["report_md"].read_text(encoding="utf-8")
    assert "Contour 1 Evaluation Report" in md
