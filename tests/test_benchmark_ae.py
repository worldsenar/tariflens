"""Offline tests for Matrix A-E benchmark runner, context scaling, and plotting."""

from pathlib import Path

from benchmarks.plot_ae import generate_ae_report
from benchmarks.run_ae import MockStreamingClient, run_ae_matrix, run_context_scaling


def test_run_ae_matrix_caching_semantics_and_reports(tmp_path: Path) -> None:
    mock_client = MockStreamingClient()
    ae_data = run_ae_matrix(
        client=mock_client,
        embedder_kind="hashing",
        full_context_max_words=1200,
        min_score=0.05,
        db_url=f"sqlite:///{tmp_path / 'ae.db'}",
        jsonl_path=tmp_path / "ae.jsonl",
    )
    records = {(r["config_id"], r["scenario"]): r for r in ae_data["records"]}
    assert len(records) == 15

    # A and C disable prefix cache via unique nonce
    assert records[("A", "warm_new_question")]["cached_tokens"] == 0
    assert records[("C", "warm_new_question")]["cached_tokens"] == 0

    # B (Full Context + Prefix Cache) reuses the full prefix on warm_new_question
    assert records[("B", "warm_new_question")]["cached_tokens"] > 0
    # D (RAG + Prefix Cache) gets different chunks on warm_new_question, so full
    # RAG context prefix reuse happens on repeated_query
    assert records[("D", "repeated_query")]["cached_tokens"] > 0

    # E hits application cache on repeated_query
    assert records[("E", "repeated_query")]["app_cache_hit"] is True
    assert records[("E", "repeated_query")]["retrieval_cache_hit"] is True

    # Context scaling captures OOM / context limit cleanly without crashing
    scaling_client = MockStreamingClient(fail_over_tokens=20000)
    scaling = run_context_scaling(
        client=scaling_client,
        target_tokens=(4000, 8000, 16000, 32000),
    )
    statuses = {p["target_tokens"]: p["status"] for p in scaling["points"]}
    assert statuses[4000] == "ok"
    assert statuses[32000] == "oom_or_context_limit"

    paths = generate_ae_report(ae_data, scaling, output_dir=tmp_path / "plots")
    assert paths["report_md"].is_file()
    assert paths["ttft_chart"].is_file()
    assert paths["cache_chart"].is_file()
    assert paths["scaling_chart"].is_file()
