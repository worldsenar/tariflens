# TarifLens

**Benchmarking Small Language Models for Energy Tariff Document Intelligence**

*An evidence-grounded document intelligence and regulatory decision-support pipeline for German electricity tariffs (`Preisblatt`), combining structured LLM extraction, deterministic verification and cost calculation, metadata-filtered RAG, and GPU inference optimization with vLLM.*

> **Status:** Stage 1 (Feasibility & Colab vLLM PoC) — in progress.  
> Full roadmap split into **Release 1** and **Release 2** is documented in [docs/PLAN.md](docs/PLAN.md).

---

## Core Engineering Questions Evaluated

1. **Regex vs. Small LLM (`Qwen3-4B`):** When is a deterministic parser enough, and where does an LLM justify its latency?
2. **Trustworthy Extraction:** How does independent Python **Evidence Tracking** (`verified`, `needs_review`, `not_present`, `ambiguous`, `extraction_failed`) catch hallucinations behind valid Pydantic JSON?
3. **Full Context + Prefix Cache vs. RAG (Matrix A–E):** Under which workload scenarios (cold corpus, warm corpus + new question, repeated query) and context sizes (`4K → 32K`) does `Full Context + Prefix Caching` outperform or lose to `RAG`?
4. **Business Impact:** Translating tariff diffs into deterministic **Annual Cost Impact** (`Jahresverbrauch`) and human-review flags.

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
