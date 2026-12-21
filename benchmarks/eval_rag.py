"""Evaluate Contour 2 metadata-filtered RAG (Recall@5, citations, leaks, abstention, cache)."""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path
from typing import Any

from tariflens.retrieval import (
    HashingEmbedder,
    MetadataFilter,
    MetadataFilteredFAISSIndex,
    MultilingualE5Embedder,
    RetrievalCache,
    load_corpus_chunks,
)

KB_DIR = Path("datasets/knowledge_base")


def evaluate_rag(
    kb_dir: Path = KB_DIR,
    embedder_kind: str = "e5",
    model_name: str = "intfloat/multilingual-e5-small",
    top_k: int = 5,
    min_score: float = 0.85,
) -> dict[str, Any]:
    """Build index, run cold + cached evaluation over eval_questions.json, return metrics."""
    chunks, corpus_hash = load_corpus_chunks(kb_dir)
    manifest = json.loads((kb_dir / "corpus_manifest.json").read_text(encoding="utf-8"))
    questions = json.loads((kb_dir / "eval_questions.json").read_text(encoding="utf-8"))

    embedder = (
        HashingEmbedder(dimension=384)
        if embedder_kind == "hashing"
        else MultilingualE5Embedder(model_name=model_name)
    )
    cache = RetrievalCache()

    t_idx = time.perf_counter()
    index = MetadataFilteredFAISSIndex(
        embedder=embedder,
        chunks=chunks,
        corpus_hash=corpus_hash,
        cache=cache,
    )
    index_build_ms = round((time.perf_counter() - t_idx) * 1000.0, 2)

    answerable = 0
    unanswerable = 0
    recall_at_3_hits = 0
    recall_at_5_hits = 0
    section_hits = 0
    mrr_sum = 0.0
    metadata_leaks = 0
    abstention_tp = 0
    abstention_tn = 0
    abstention_fp = 0
    abstention_fn = 0

    cold_latencies: list[float] = []
    cached_latencies: list[float] = []
    cache_hits_second_pass = 0
    details: list[dict[str, Any]] = []

    ans_scores: list[float] = []
    unans_scores: list[float] = []

    for q in questions:
        flt = MetadataFilter(**q.get("filters", {}))
        t0 = time.perf_counter()
        res_cold = index.search(
            q["query"], filters=flt, top_k=top_k, min_score=min_score, use_cache=True
        )
        cold_ms = (time.perf_counter() - t0) * 1000.0
        cold_latencies.append(cold_ms)

        t1 = time.perf_counter()
        res_warm = index.search(
            q["query"], filters=flt, top_k=top_k, min_score=min_score, use_cache=True
        )
        warm_ms = (time.perf_counter() - t1) * 1000.0
        cached_latencies.append(warm_ms)
        if res_warm.cache_hit:
            cache_hits_second_pass += 1

        hit_doc_ids = [h.chunk.metadata.doc_id for h in res_cold.hits]
        hit_sections = [h.chunk.metadata.section_ref for h in res_cold.hits]
        forbidden = set(q.get("forbidden_doc_ids", []))
        leaked = [d for d in hit_doc_ids if d in forbidden]
        metadata_leaks += len(leaked)

        best_score = res_cold.best_raw_score
        if q.get("unanswerable"):
            unanswerable += 1
            if best_score is not None:
                unans_scores.append(best_score)
            if res_cold.abstained:
                abstention_tp += 1
            else:
                abstention_fn += 1
        else:
            answerable += 1
            if best_score is not None:
                ans_scores.append(best_score)
            if res_cold.abstained:
                abstention_fp += 1
            else:
                abstention_tn += 1

            exp_docs = set(q.get("expected_doc_ids", []))
            if any(d in exp_docs for d in hit_doc_ids[:3]):
                recall_at_3_hits += 1
            if any(d in exp_docs for d in hit_doc_ids[:5]):
                recall_at_5_hits += 1
                for rank_idx, d in enumerate(hit_doc_ids[:5], start=1):
                    if d in exp_docs:
                        mrr_sum += 1.0 / rank_idx
                        break

            exp_secs = q.get("expected_sections", [])
            if any(
                any(exp_s.lower() in hs.lower() for exp_s in exp_secs) for hs in hit_sections[:5]
            ):
                section_hits += 1

        details.append(
            {
                "question_id": q["question_id"],
                "unanswerable": bool(q.get("unanswerable")),
                "abstained": res_cold.abstained,
                "abstention_reason": res_cold.abstention_reason,
                "best_raw_score": best_score,
                "top_docs": hit_doc_ids[:5],
                "top_sections": hit_sections[:5],
                "leaked_docs": leaked,
            }
        )

    total_q = len(questions)
    summary: dict[str, Any] = {
        "embedder": embedder.model_name,
        "index_version": index.index_version,
        "corpus_docs": manifest["document_count"],
        "corpus_words": manifest["total_words"],
        "estimated_corpus_tokens": manifest["estimated_total_tokens"],
        "chunk_count": len(chunks),
        "index_build_ms": index_build_ms,
        "top_k": top_k,
        "min_score": min_score,
        "question_count": total_q,
        "answerable_count": answerable,
        "unanswerable_count": unanswerable,
        "recall_at_3": round(recall_at_3_hits / answerable, 4) if answerable else 0.0,
        "recall_at_5": round(recall_at_5_hits / answerable, 4) if answerable else 0.0,
        "mrr_at_5": round(mrr_sum / answerable, 4) if answerable else 0.0,
        "section_citation_hit_at_5": round(section_hits / answerable, 4) if answerable else 0.0,
        "metadata_leak_count": metadata_leaks,
        "abstention_recall_unanswerable": (
            round(abstention_tp / unanswerable, 4) if unanswerable else 0.0
        ),
        "false_abstention_rate": round(abstention_fp / answerable, 4) if answerable else 0.0,
        "abstention_accuracy": (
            round((abstention_tp + abstention_tn) / total_q, 4) if total_q else 0.0
        ),
        "answerable_score_range": (
            [round(min(ans_scores), 4), round(max(ans_scores), 4)] if ans_scores else []
        ),
        "unanswerable_score_range": (
            [round(min(unans_scores), 4), round(max(unans_scores), 4)] if unans_scores else []
        ),
        "avg_cold_latency_ms": (
            round(sum(cold_latencies) / len(cold_latencies), 3) if cold_latencies else 0.0
        ),
        "avg_cached_latency_ms": (
            round(sum(cached_latencies) / len(cached_latencies), 3) if cached_latencies else 0.0
        ),
        "cache_hit_rate": round(cache_hits_second_pass / total_q, 4) if total_q else 0.0,
        "details": details,
    }
    return summary


def write_rag_markdown(summary: dict[str, Any], path: Path) -> None:
    lines = [
        "# Contour 2 RAG Evaluation Report (Austrian Regulatory Corpus)",
        "",
        f"- **Embedder:** `{summary['embedder']}`",
        (
            f"- **Corpus:** {summary['corpus_docs']} docs | "
            f"{summary['corpus_words']:,} words | "
            f"~{summary['estimated_corpus_tokens']:,} tokens | "
            f"{summary['chunk_count']} chunks"
        ),
        (
            f"- **Index build time:** {summary['index_build_ms']:.1f} ms | "
            f"`min_score={summary['min_score']}` | `top_k={summary['top_k']}`"
        ),
        "",
        "## Key Metrics",
        "",
        "| Метрика | Значение |",
        "|---|---:|",
        f"| Recall@3 (answerable) | {summary['recall_at_3'] * 100:.1f}% |",
        f"| Recall@5 (answerable) | {summary['recall_at_5'] * 100:.1f}% |",
        f"| MRR@5 | {summary['mrr_at_5']:.3f} |",
        f"| Section Citation Hit@5 | {summary['section_citation_hit_at_5'] * 100:.1f}% |",
        f"| Metadata Leak Count | {summary['metadata_leak_count']} |",
        (
            f"| Abstention Accuracy (overall) | {summary['abstention_accuracy'] * 100:.1f}% |"
        ),
        (
            f"| Abstention Recall (unanswerable) | "
            f"{summary['abstention_recall_unanswerable'] * 100:.1f}% |"
        ),
        f"| False Abstention Rate | {summary['false_abstention_rate'] * 100:.1f}% |",
        f"| Answerable score range | `{summary['answerable_score_range']}` |",
        f"| Unanswerable score range | `{summary['unanswerable_score_range']}` |",
        f"| Avg Cold Latency (ms) | {summary['avg_cold_latency_ms']:.3f} |",
        f"| Avg Cached Latency (ms) | {summary['avg_cached_latency_ms']:.3f} |",
        f"| Retrieval Cache Hit Rate (2nd pass) | {summary['cache_hit_rate'] * 100:.1f}% |",
        "",
        "## Per-Question Summary",
        "",
        "| ID | Type | Abstained | Best Score | Top Doc | Top Section | Leaks |",
        "|---|---|---|---:|---|---|---:|",
    ]
    for d in summary["details"]:
        qtype = "unanswerable" if d["unanswerable"] else "answerable"
        top_doc = d["top_docs"][0] if d["top_docs"] else "—"
        top_sec = d["top_sections"][0] if d["top_sections"] else "—"
        score_str = f"{d['best_raw_score']:.3f}" if d["best_raw_score"] is not None else "—"
        lines.append(
            f"| `{d['question_id']}` | {qtype} | {d['abstained']} | {score_str} | "
            f"`{top_doc}` | `{top_sec}` | {len(d['leaked_docs'])} |"
        )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate Contour 2 metadata-filtered RAG.")
    parser.add_argument("--embedder", choices=["e5", "hashing"], default="e5")
    parser.add_argument("--model", default="intfloat/multilingual-e5-small")
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument("--min-score", type=float, default=0.85)
    parser.add_argument("--output-json", default="benchmarks/reports/rag_eval.json")
    parser.add_argument("--output-md", default="benchmarks/reports/rag_eval_report.md")
    args = parser.parse_args()

    summary = evaluate_rag(
        embedder_kind=args.embedder,
        model_name=args.model,
        top_k=args.top_k,
        min_score=args.min_score,
    )
    out_json = Path(args.output_json)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    write_rag_markdown(summary, Path(args.output_md))

    print(f"Saved RAG evaluation -> {out_json} and {args.output_md}")
    print(
        f"  Tokens: ~{summary['estimated_corpus_tokens']:,} | Chunks: {summary['chunk_count']} | "
        f"Recall@5: {summary['recall_at_5'] * 100:.1f}% | "
        f"Section@5: {summary['section_citation_hit_at_5'] * 100:.1f}%"
    )
    print(
        f"  Leaks: {summary['metadata_leak_count']} | "
        f"Abstention Acc: {summary['abstention_accuracy'] * 100:.1f}% | "
        f"Scores ans={summary['answerable_score_range']} unans={summary['unanswerable_score_range']}"
    )


if __name__ == "__main__":
    main()
