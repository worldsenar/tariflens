# TarifLens

**Benchmarking Small Language Models for Energy Tariff Document Intelligence**

*An evidence-grounded document intelligence and regulatory decision-support pipeline for Austrian electricity tariffs (`Preisblatt` / `Tarifblatt`, 20% USt, ElWOG 2010 / E-Control), combining structured LLM extraction, deterministic verification and cost calculation, metadata-filtered RAG, and GPU inference optimization with vLLM.*

> **Status:** Stage 1 (Colab `vLLM` PoC on `NVIDIA L4`) — completed. Stage 2 (AT Dataset Generator, Parser & Cache, Regex Baseline, Evidence Tracking, Deterministic Diff & Cost Impact) — in progress.  
> Full roadmap split into **Release 1** and **Release 2** is documented in [docs/PLAN.md](docs/PLAN.md).

## Stage 1 Verified Highlights (`NVIDIA L4`, `22 GB VRAM`, `bfloat16`)

- `vLLM` + `Qwen/Qwen3-4B-Instruct-2507` startup: **240.1 s** (`--enable-prefix-caching`, `--enable-prompt-tokens-details`).
- Prefix Caching (`5,340` → `5,345` prompt tokens, new question on shared prefix):
  - **COLD:** `cached_tokens = 0` (`0.0%`), `TTFT = 985.4 ms`, `28.8 tok/s`
  - **WARM:** `cached_tokens = 5,312` (`99.4%`), `TTFT = 81.5 ms`, `28.1 tok/s` → **`12.09×` TTFT speedup**
- Structured JSON extraction + Python quote check: valid JSON, **5/5 fields** with `quote_in_doc=True` (`TTFT = 85.0 ms`, `30.1 tok/s`).

---

## Core Engineering Questions Evaluated

1. **Regex vs. Small LLM (`Qwen3-4B`):** When is a deterministic parser enough, and where does an LLM justify its latency?
2. **Trustworthy Extraction:** How does independent Python **Evidence Tracking** (`verified`, `needs_review`, `not_present`, `ambiguous`, `extraction_failed`) catch hallucinations behind valid Pydantic JSON?
3. **Full Context + Prefix Cache vs. RAG (Matrix A–E):** Under which workload scenarios (cold corpus, warm corpus + new question, repeated query) and context sizes (`4K → 32K`) does `Full Context + Prefix Caching` outperform or lose to `RAG`?
4. **Business Impact:** Translating tariff diffs into deterministic **Annual Cost Impact** (`Jahresverbrauch`, Austrian **20% USt**, `Gratismonate`, `Neukundenbonus`) and human-review flags.

---

## Repository Structure

```text
tariflens/
├── src/tariflens/
│   ├── ingestion/     # PDF parsing (pdfplumber/PyMuPDF) & Document Cache
│   ├── extraction/    # Regex baseline, vLLM client, Pydantic schemas, Evidence Tracking
│   ├── retrieval/     # FAISS, Multilingual E5, metadata filtering, Retrieval Cache
│   ├── pipeline/      # Orchestrated workflow, deterministic diff, rules, Annual Cost Impact
│   ├── storage/       # SQLite + SQLAlchemy experiment store & JSONL metrics
│   └── api/           # FastAPI endpoints (/analyze-diff, /impact, /health)
├── datasets/          # Synthetic PDF+GT generator, holdout real PDFs, RAG knowledge base
├── benchmarks/        # A–E benchmark runner, evaluator, generated plots & reports
├── notebooks/         # 01_inference_poc.ipynb, 02_benchmark.ipynb (thin Colab runners)
├── tests/             # Local pytest suite (no GPU required)
├── docs/              # PLAN.md and architecture notes
├── pyproject.toml
└── .env.example
```

---

## Quick Start (Local Development & Tests)

```bash
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
pytest
```

For GPU inference experiments in Google Colab, open `notebooks/01_inference_poc.ipynb`.
