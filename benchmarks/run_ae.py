"""Matrix A-E benchmark runner and context scaling experiment (4K -> 32K tokens)."""

from __future__ import annotations

import argparse
import hashlib
import json
import time
import uuid
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from openai import OpenAI

from tariflens.config import settings
from tariflens.retrieval import (
    HashingEmbedder,
    MetadataFilter,
    MetadataFilteredFAISSIndex,
    MultilingualE5Embedder,
    RetrievalCache,
    load_corpus_chunks,
)
from tariflens.storage import JsonlMetricsLogger, MetricLogEntry, TarifLensRepository

KB_DIR = Path("datasets/knowledge_base")

MATRIX_CONFIGS: tuple[dict[str, Any], ...] = (
    {"id": "A", "label": "Full + No Prefix Cache", "mode": "full", "prefix_cache": False, "app_cache": False},
    {"id": "B", "label": "Full + Prefix Cache", "mode": "full", "prefix_cache": True, "app_cache": False},
    {"id": "C", "label": "RAG + No Prefix Cache", "mode": "rag", "prefix_cache": False, "app_cache": False},
    {"id": "D", "label": "RAG + Prefix Cache", "mode": "rag", "prefix_cache": True, "app_cache": False},
    {"id": "E", "label": "RAG + Prefix + App Cache", "mode": "rag", "prefix_cache": True, "app_cache": True},
)

WORKLOAD_SCENARIOS: tuple[dict[str, Any], ...] = (
    {
        "scenario": "cold_new_query",
        "query": "Wie lange ist die gesetzliche Vorlaufzeit für Preisänderungen laut § 80 ElWOG 2010?",
        "expected_ref": "§ 80",
        "filters": {"supplier": "Wien Energie", "contract_type": "Fixpreis", "as_of_date": "2026-06-01"},
    },
    {
        "scenario": "warm_new_question",
        "query": "Wann müssen Preiserhöhungen laut CRM-POL-01 an den Team Lead Pricing eskaliert werden?",
        "expected_ref": "CRM-POL-01",
        "filters": {"supplier": "Wien Energie", "contract_type": "Fixpreis", "as_of_date": "2026-06-01"},
    },
    {
        "scenario": "repeated_query",
        "query": "Wie lange ist die gesetzliche Vorlaufzeit für Preisänderungen laut § 80 ElWOG 2010?",
        "expected_ref": "§ 80",
        "filters": {"supplier": "Wien Energie", "contract_type": "Fixpreis", "as_of_date": "2026-06-01"},
    },
)

_SYSTEM_BASE = (
    "Du bist ein präziser Assistent für österreichische Stromtarife (20 % USt., ElWOG 2010). "
    "Antworte kurz auf Deutsch und zitiere den relevanten Paragraphen oder Policy-Code."
)


def _gpu_memory_mb() -> float | None:
    try:
        import torch

        if torch.cuda.is_available():
            return round(torch.cuda.memory_allocated() / (1024 ** 2), 1)
    except Exception:  # noqa: BLE001
        return None
    return None


def _build_full_corpus_text(kb_dir: Path, max_words: int | None = None) -> str:
    manifest = json.loads((kb_dir / "corpus_manifest.json").read_text(encoding="utf-8"))
    blocks: list[str] = []
    for doc in manifest["documents"]:
        # Exclude expired historical AGB in default full-context advisory prompt.
        if doc.get("valid_until") is not None:
            continue
        text = (kb_dir / doc["path"]).read_text(encoding="utf-8").strip()
        blocks.append(f"### Dokument: {doc['doc_id']}\n{text}")
    joined = "\n\n".join(blocks)
    if max_words is None:
        return joined
    words = joined.split()
    if len(words) >= max_words:
        return " ".join(words[:max_words])
    # Honestly repeat the reference manual block if target exceeds base corpus words.
    repeated = words.copy()
    while len(repeated) < max_words:
        repeated.extend(words[: max_words - len(repeated)])
    return " ".join(repeated)


def _streaming_chat(
    client: Any,
    model: str,
    messages: list[dict[str, str]],
    max_tokens: int = 160,
) -> dict[str, Any]:
    t0 = time.perf_counter()
    ttft_ms: float | None = None
    chunks: list[str] = []
    usage: Any = None

    stream = client.chat.completions.create(
        model=model,
        messages=messages,
        temperature=0.0,
        max_tokens=max_tokens,
        stream=True,
        stream_options={"include_usage": True},
    )
    for chunk in stream:
        choices = getattr(chunk, "choices", None) or []
        if choices:
            delta = getattr(choices[0], "delta", None)
            content = getattr(delta, "content", None) if delta is not None else None
            if content:
                if ttft_ms is None:
                    ttft_ms = (time.perf_counter() - t0) * 1000.0
                chunks.append(content)
        if getattr(chunk, "usage", None) is not None:
            usage = chunk.usage

    total_ms = (time.perf_counter() - t0) * 1000.0
    text = "".join(chunks)
    prompt_tokens = getattr(usage, "prompt_tokens", 0) or 0 if usage else 0
    completion_tokens = getattr(usage, "completion_tokens", 0) or 0 if usage else 0
    cached_tokens = 0
    if usage is not None:
        details = getattr(usage, "prompt_tokens_details", None)
        if details is not None:
            cached_tokens = getattr(details, "cached_tokens", 0) or 0

    gen_s = max((total_ms - (ttft_ms or total_ms)) / 1000.0, 1e-6)
    tps = completion_tokens / gen_s if completion_tokens else 0.0

    return {
        "text": text,
        "ttft_ms": round(ttft_ms or total_ms, 2),
        "total_latency_ms": round(total_ms, 2),
        "prompt_tokens": prompt_tokens,
        "cached_tokens": cached_tokens,
        "cached_ratio": round(cached_tokens / prompt_tokens, 4) if prompt_tokens else 0.0,
        "completion_tokens": completion_tokens,
        "tokens_per_second": round(tps, 2),
    }


class MockStreamingClient:
    """Deterministic local mock mimicking vLLM Prefix Caching behavior for offline tests."""

    def __init__(self, fail_over_tokens: int | None = None) -> None:
        self._seen_prefixes: set[str] = set()
        self._fail_over_tokens = fail_over_tokens
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, messages: list[dict[str, str]], **kwargs: Any):
        system_text = messages[0]["content"]
        user_text = messages[-1]["content"]
        prompt_tokens = max(50, int(len(system_text.split()) * 1.45) + len(user_text.split()))
        if self._fail_over_tokens is not None and prompt_tokens > self._fail_over_tokens:
            raise RuntimeError("CUDA out of memory / max_model_len exceeded")

        prefix_hash = hashlib.sha256(system_text.encode("utf-8")).hexdigest()[:16]
        is_cached = prefix_hash in self._seen_prefixes
        self._seen_prefixes.add(prefix_hash)
        cached_tokens = int(prompt_tokens * 0.92) if is_cached else 0

        answer = (
            "Laut § 80 ElWOG 2010 beträgt die Vorlaufzeit mindestens 1 Monat "
            "und gemäß CRM-POL-01 erfolgt die Eskalation ab +10 %."
        )
        return iter(
            [
                SimpleNamespace(
                    choices=[SimpleNamespace(delta=SimpleNamespace(content=answer))],
                    usage=None,
                ),
                SimpleNamespace(
                    choices=[],
                    usage=SimpleNamespace(
                        prompt_tokens=prompt_tokens,
                        completion_tokens=28,
                        prompt_tokens_details=SimpleNamespace(cached_tokens=cached_tokens),
                    ),
                ),
            ]
        )


def _format_rag_context(hits: list[Any]) -> str:
    blocks = []
    for h in hits:
        m = h.chunk.metadata
        blocks.append(f"[{m.doc_id} | {m.section_ref}]\n{h.chunk.text}")
    return "\n\n".join(blocks)


def _app_cache_key(cfg_id: str, query: str, filters: MetadataFilter, index_version: str) -> str:
    raw = f"{cfg_id}|{index_version}|{query.strip().lower()}|{filters.canonical_json()}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def run_ae_matrix(
    kb_dir: Path = KB_DIR,
    client: Any | None = None,
    embedder_kind: str = "e5",
    model: str = "Qwen/Qwen3-4B-Instruct-2507",
    full_context_max_words: int = 10000,
    top_k: int = 5,
    min_score: float = 0.85,
    db_url: str | None = None,
    jsonl_path: str | Path | None = None,
) -> dict[str, Any]:
    """Run all 5 configurations (A-E) across the 3 workload scenarios."""
    if client is None:
        client = OpenAI(base_url=settings.llm_base_url, api_key=settings.llm_api_key)

    chunks, corpus_hash = load_corpus_chunks(kb_dir)
    embedder = (
        HashingEmbedder(dimension=384)
        if embedder_kind == "hashing"
        else MultilingualE5Embedder(model_name=settings.embedding_model)
    )
    ret_cache = RetrievalCache()
    rag_index = MetadataFilteredFAISSIndex(
        embedder=embedder, chunks=chunks, corpus_hash=corpus_hash, cache=ret_cache
    )
    full_context_text = _build_full_corpus_text(kb_dir, max_words=full_context_max_words)

    repo = TarifLensRepository(db_url or settings.database_url)
    repo.init_db()
    logger = JsonlMetricsLogger(jsonl_path or settings.log_jsonl_path)
    run_id = repo.start_benchmark_run(
        run_name=f"ae_matrix_{uuid.uuid4().hex[:8]}",
        extractor_name=model,
        dataset_name="synthetic_at_kb_v1",
    )

    response_cache: dict[str, str] = {}
    records: list[dict[str, Any]] = []

    for cfg in MATRIX_CONFIGS:
        for sc in WORKLOAD_SCENARIOS:
            flt = MetadataFilter(**sc["filters"])
            nonce = f"[run-nonce: {uuid.uuid4().hex}]\n" if not cfg["prefix_cache"] else ""

            app_cache_hit = False
            retrieval_cache_hit = False

            if cfg["mode"] == "rag":
                # For C/D disable RetrievalCache; for E enable RetrievalCache + response cache.
                t_ret = time.perf_counter()
                ret = rag_index.search(
                    sc["query"],
                    filters=flt,
                    top_k=top_k,
                    min_score=min_score,
                    use_cache=cfg["app_cache"],
                )
                retrieval_ms = (time.perf_counter() - t_ret) * 1000.0
                retrieval_cache_hit = ret.cache_hit
                context_text = _format_rag_context(ret.hits)
            else:
                retrieval_ms = 0.0
                context_text = full_context_text

            app_key = _app_cache_key(cfg["id"], sc["query"], flt, rag_index.index_version)
            if cfg["app_cache"] and app_key in response_cache:
                app_cache_hit = True
                t_hit = time.perf_counter()
                answer_text = response_cache[app_key]
                hit_ms = round((time.perf_counter() - t_hit) * 1000.0 + retrieval_ms, 3)
                res = {
                    "text": answer_text,
                    "ttft_ms": hit_ms,
                    "total_latency_ms": hit_ms,
                    "prompt_tokens": 0,
                    "cached_tokens": 0,
                    "cached_ratio": 1.0,
                    "completion_tokens": 0,
                    "tokens_per_second": 0.0,
                }
            else:
                system_prompt = f"{nonce}{_SYSTEM_BASE}\n\n### Kontext:\n{context_text}"
                messages = [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": sc["query"]},
                ]
                res = _streaming_chat(client, model=model, messages=messages)
                res["ttft_ms"] = round(res["ttft_ms"] + retrieval_ms, 2)
                res["total_latency_ms"] = round(res["total_latency_ms"] + retrieval_ms, 2)
                if cfg["app_cache"]:
                    response_cache[app_key] = res["text"]

            citation_hit = sc["expected_ref"].lower() in res["text"].lower()
            gpu_mb = _gpu_memory_mb()

            entry = MetricLogEntry(
                request_id=f"ae_{cfg['id']}_{sc['scenario']}_{uuid.uuid4().hex[:6]}",
                model=model,
                prompt_version=f"ae-{cfg['id']}",
                input_tokens=res["prompt_tokens"],
                cached_tokens=res["cached_tokens"],
                output_tokens=res["completion_tokens"],
                ttft_ms=res["ttft_ms"],
                total_latency_ms=res["total_latency_ms"],
                tokens_per_second=res["tokens_per_second"],
                validation_status="app_cache_hit" if app_cache_hit else "ok",
                gpu_memory_mb=gpu_mb,
            )
            logger.log(entry)
            repo.save_inference_metric(entry, benchmark_run_id=run_id)

            records.append(
                {
                    "config_id": cfg["id"],
                    "config_label": cfg["label"],
                    "mode": cfg["mode"],
                    "prefix_cache": cfg["prefix_cache"],
                    "app_cache": cfg["app_cache"],
                    "scenario": sc["scenario"],
                    "prompt_tokens": res["prompt_tokens"],
                    "cached_tokens": res["cached_tokens"],
                    "cached_ratio": res["cached_ratio"],
                    "ttft_ms": res["ttft_ms"],
                    "total_latency_ms": res["total_latency_ms"],
                    "tokens_per_second": res["tokens_per_second"],
                    "retrieval_ms": round(retrieval_ms, 3),
                    "retrieval_cache_hit": retrieval_cache_hit,
                    "app_cache_hit": app_cache_hit,
                    "citation_hit": citation_hit,
                    "gpu_memory_mb": gpu_mb,
                }
            )

    summary = {
        "benchmark_run_id": run_id,
        "model": model,
        "embedder": embedder.model_name,
        "full_context_max_words": full_context_max_words,
        "records": records,
    }
    repo.finish_benchmark_run(run_id, {"record_count": len(records)})
    return summary


def run_context_scaling(
    kb_dir: Path = KB_DIR,
    client: Any | None = None,
    model: str = "Qwen/Qwen3-4B-Instruct-2507",
    target_tokens: tuple[int, ...] = (4000, 8000, 16000, 32000),
) -> dict[str, Any]:
    """Measure TTFT, latency, quality, and OOM boundaries across 4K -> 32K context sizes."""
    if client is None:
        client = OpenAI(base_url=settings.llm_base_url, api_key=settings.llm_api_key)

    question = "Wie lange ist die gesetzliche Vorlaufzeit für Preisänderungen laut § 80 ElWOG 2010?"
    points: list[dict[str, Any]] = []

    for tgt in target_tokens:
        approx_words = max(500, int(tgt / 1.45))
        ctx = _build_full_corpus_text(kb_dir, max_words=approx_words)
        # Unique nonce so each scaling point measures cold prefill cost cleanly.
        system_prompt = f"[scaling-nonce: {tgt}-{uuid.uuid4().hex}]\n{_SYSTEM_BASE}\n\n{ctx}"
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": question},
        ]
        try:
            res = _streaming_chat(client, model=model, messages=messages, max_tokens=120)
            points.append(
                {
                    "target_tokens": tgt,
                    "status": "ok",
                    "prompt_tokens": res["prompt_tokens"],
                    "ttft_ms": res["ttft_ms"],
                    "total_latency_ms": res["total_latency_ms"],
                    "tokens_per_second": res["tokens_per_second"],
                    "citation_hit": "§ 80" in res["text"],
                    "gpu_memory_mb": _gpu_memory_mb(),
                    "error": None,
                }
            )
        except Exception as exc:  # noqa: BLE001
            points.append(
                {
                    "target_tokens": tgt,
                    "status": "oom_or_context_limit",
                    "prompt_tokens": None,
                    "ttft_ms": None,
                    "total_latency_ms": None,
                    "tokens_per_second": None,
                    "citation_hit": False,
                    "gpu_memory_mb": _gpu_memory_mb(),
                    "error": f"{type(exc).__name__}: {exc}",
                }
            )

    return {"model": model, "points": points}


def main() -> None:
    parser = argparse.ArgumentParser(description="Run A-E matrix and context scaling benchmarks.")
    parser.add_argument("--base-url", default=settings.llm_base_url)
    parser.add_argument("--api-key", default=settings.llm_api_key)
    parser.add_argument("--model", default=settings.llm_model)
    parser.add_argument("--embedder", choices=["e5", "hashing"], default="e5")
    parser.add_argument("--full-context-words", type=int, default=10000)
    parser.add_argument("--mock", action="store_true", help="Run locally with mock vLLM client.")
    parser.add_argument("--skip-scaling", action="store_true")
    parser.add_argument("--output-ae", default="benchmarks/reports/ae_benchmark.json")
    parser.add_argument("--output-scaling", default="benchmarks/reports/context_scaling.json")
    args = parser.parse_args()

    client: Any = (
        MockStreamingClient()
        if args.mock
        else OpenAI(base_url=args.base_url, api_key=args.api_key)
    )
    ae_summary = run_ae_matrix(
        client=client,
        embedder_kind=args.embedder,
        model=args.model,
        full_context_max_words=args.full_context_words,
    )
    out_ae = Path(args.output_ae)
    out_ae.parent.mkdir(parents=True, exist_ok=True)
    out_ae.write_text(json.dumps(ae_summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Saved A-E benchmark -> {out_ae} ({len(ae_summary['records'])} runs)")

    if not args.skip_scaling:
        scaling_summary = run_context_scaling(client=client, model=args.model)
        out_sc = Path(args.output_scaling)
        out_sc.parent.mkdir(parents=True, exist_ok=True)
        out_sc.write_text(
            json.dumps(scaling_summary, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print(f"Saved context scaling -> {out_sc} ({len(scaling_summary['points'])} points)")


if __name__ == "__main__":
    main()
