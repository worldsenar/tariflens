# TarifLens

[![CI](https://github.com/worldsenar/tariflens/actions/workflows/ci.yml/badge.svg)](https://github.com/worldsenar/tariflens/actions/workflows/ci.yml)

**Benchmarking Small Language Models for Austrian Energy Tariff Document Intelligence**

*An evidence-grounded document intelligence and regulatory decision-support pipeline for Austrian electricity tariffs (`Preisblatt` / `Tarifblatt`, **20% USt**, **ElWOG 2010 / E-Control**), combining structured LLM extraction, deterministic verification and annual cost calculation, metadata-filtered RAG, and GPU inference optimization with vLLM.*

> **Status:** Complete end-to-end Release 1 & Release 2 pipeline — **all GPU benchmarks executed on Colab `NVIDIA L4` (`22 GB VRAM`, `bfloat16`, `vLLM`)**.  
> Full roadmap: [docs/PLAN.md](docs/PLAN.md).

---

## Live Example: Annual Cost Impact (`at_pair_08`, `3,500 kWh`, `20% USt`)

```text
TarifLens Comparison Report (AT, 20% USt, Jahresverbrauch: 3,500 kWh)
  V1: at_pair_08_v1.pdf | V2: at_pair_08_v2.pdf
  Changes detected: True | Prüfung erforderlich: True
  Normalized Field Diffs:
    [Δ] arbeitspreis                 | V1=17.9 | V2=20.5 | delta=2.6 (ct/kWh (brutto))
    [=] grundpreis                   | V1=54.0 | V2=54.0 | delta=0.0 (€/Jahr (brutto))
    [Δ] gratismonate                 | V1=None | V2=1.0  | delta=None (Monate)
  Annual Cost Impact (EUR brutto):
    1. Jahr:   V1=680.50 € -> V2=711.71 € (Δ +31.21 €, +4.6%)
    Recurring: V1=680.50 € -> V2=771.50 € (Δ +91.00 €, +13.4%)
  Risk Flags:
    - [HIGH] ARBEITSPREIS_INCREASE: Arbeitspreis steigt um +2.60 ct/kWh brutto (+14.5%).
```

---

## Measured Results So Far

### Stage 1 — Colab `vLLM` Feasibility (`NVIDIA L4`, `22 GB VRAM`, `bfloat16`)
- Model startup (`Qwen/Qwen3-4B-Instruct-2507`): **240.1 s** (`--enable-prefix-caching`, `--enable-prompt-tokens-details`).
- Prefix Caching (`5,340 → 5,345` prompt tokens, new question on shared prefix):
  - **COLD:** `cached_tokens = 0` (`0.0%`), `TTFT = 985.4 ms`, `28.8 tok/s`
  - **WARM:** `cached_tokens = 5,312` (`99.4%`), `TTFT = 81.5 ms`, `28.1 tok/s` → **`12.09×` TTFT speedup**
- Structured JSON extraction + Python quote check: valid JSON, **5/5 fields** with `quote_in_doc=True` (`TTFT = 85.0 ms`, `30.1 tok/s`).

### Stage 3 — Contour 1 Synthetic (`synthetic_at_v1`: 24 pairs / 48 PDFs / 336 fields)
| Metric | Regex Baseline | Qwen3-4B (vLLM, L4) |
|---|---:|---:|
| Field-level Accuracy | **100.0%** | **99.1%** (`333/336`) |
| Missing Field Detection (`not_present` F1) | **100.0%** | **100.0%** |
| Ambiguous Detection Rate | **100.0%** (`2/2`) | **50.0%** (`1/2`) |
| Zero-Diff Accuracy (`netto↔brutto`, `€/M↔€/Y`, layout shift) | **100.0%** | **100.0%** (`5/5`) |
| Change Detection Accuracy | **87.5%** | **91.7%** |
| Missed Material Changes | **0** | **2** |
| Cached Prompt Token Ratio | — | **66.9%** (`24,256 / 36,237`) |
| Latency P50 / P95 (ms/doc) | **0.4 / 0.6 ms** | **17,895.4 / 18,875.2 ms** (avg TTFT: `71.9 ms`) |
| Estimated Cost / 1,000 docs (L4 @ `$0.80/h`) | **$0.00** | **$3.99** |

Full report & charts: [benchmarks/reports/contour1_report.md](benchmarks/reports/contour1_report.md).  
*Honest takeaway:* On clean synthetic templates, regex is fast, free, and 100% accurate — `Qwen3-4B` hits `99.1%` (only 2 `false_review_flag` where value `12` was correct + 1 `missed_ambiguous`). On unseen real Austrian PDFs below, the gap flips dramatically.

### Stage 3b — Holdout Real Austrian PDFs (`real_at_holdout_v1`: 9 real PDFs / 6 suppliers / 63 fields)
Strict holdout set (zero tuning of regex rules or LLM prompts). Measured on Colab **`NVIDIA L4` (`22 GB VRAM`, `bfloat16`, `vLLM`)**.  
Full report & charts: [benchmarks/reports/real_pdfs_report.md](benchmarks/reports/real_pdfs_report.md).

| Metric | Regex Baseline | Qwen3-4B (vLLM, L4) |
|---|---:|---:|
| Strict Field Accuracy (value + tax + status) | **47.6%** (`30/63`) | **61.9%** (`39/63`) |
| Value Accuracy (incl. `needs_review`) | **47.6%** (`30/63`) | **87.3%** (`55/63`) |
| `arbeitspreis` / `grundpreis` Strict Accuracy | **0.0% / 0.0%** | **55.6% / 66.7%** |
| `mindestvertragsdauer_monate` / `kuendigungsfrist_wochen` | **11.1% / 22.2%** | **33.3% / 22.2%** |
| Missing Field Detection (`not_present` F1) | **70.0%** | **90.2%** |
| Ambiguous Detection Rate (incl. real PDF typo!) | **0.0%** (`0/3`) | **66.7%** (`2/3`) |
| Status `verified` / `needs_review` / `extraction_failed` | `15.9% / 0.0% / 0.0%` | `31.8% / 31.8% / 0.0%` |
| Latency P50 / P95 (ms/doc) | **3.4 / 6.7 ms** | **20,441.2 / 26,963.0 ms** (avg TTFT: `816.7 ms`) |
| Estimated Cost / 1,000 docs (L4 @ `$0.80/h`) | **$0.00** | **$4.70** |

*Key insight:* On synthetic templates, regex looks deceptively perfect (`100%`). On unseen real Austrian PDFs, **Qwen3-4B outperforms Regex by `+39.7 pp` in Value Accuracy (`87.3%` vs `47.6%`)** and catches **2/3 real ambiguities** (including the genuine Burgenland Energie supplier typo!), with `0.0%` JSON extraction failures — while Regex gets **`0.0%` on both `arbeitspreis` and `grundpreis`**. The main gap between `Strict (61.9%)` and `Value (87.3%)` is **16 correct values safely flagged as `needs_review`** by our independent Python Evidence Verifier (e.g., spelled-out German `"zwei Wochen"` / `"keine Vertragsbindung"` not containing the literal digits `2` or `0`).

### Stage 4 — Contour 2 Metadata-Filtered RAG (`intfloat/multilingual-e5-small`)
Corpus: **10 docs | 19,218 words | ~27,866 tokens | 111 chunks** (ElWOG 2010, E-Control, 5 active 2026 AGBs, 1 expired 2023–2025 AGB, internal CRM policies, AT advisory manual).

| Metric | Value |
|---|---:|
| Recall@3 / Recall@5 | **100.0% / 100.0%** |
| MRR@5 | **1.000** |
| Section Citation Hit@5 | **100.0%** |
| Metadata Leak Count (foreign supplier / expired AGB) | **0** |
| Abstention Accuracy (`min_score=0.85`, 5 unanswerable / 15 answerable) | **100.0%** (`0%` false abstentions) |
| Avg Latency (`cold` → `Retrieval Cache`) | **18.146 ms → 0.025 ms** (`100%` hit on repeat) |

Full report: [benchmarks/reports/rag_eval_report.md](benchmarks/reports/rag_eval_report.md).

### Stage 5 — Matrix `A–E` & Context Scaling (`NVIDIA L4`, `22 GB VRAM`, `max_model_len=24,576`)
Model: `Qwen/Qwen3-4B-Instruct-2507` | Embedder: `intfloat/multilingual-e5-small` | Full report & plots: [benchmarks/reports/ae_report.md](benchmarks/reports/ae_report.md).

![Matrix A-E TTFT](benchmarks/reports/ae_ttft_by_scenario.png)
![Context Scaling](benchmarks/reports/context_scaling_curve.png)

| Config | Scenario | Prompt Tok | Cached Tok | Cached % | TTFT (ms) | Total (ms) | App Cache | Citation |
|---|---|---:|---:|---:|---:|---:|:---:|:---:|
| **A** (Full + No Prefix Cache) | `cold_new_query` / `warm` / `repeat` | `17,429–17,434` | `0` | `0.0%` | `4,285–4,638` | `9,596–11,318` | — | ✅ |
| **B** (Full + Prefix Cache) | `cold_new_query` | `17,397` | `0` | `0.0%` | **`4,339.9`** | `10,994.5` | — | ✅ |
| **B** (Full + Prefix Cache) | `warm_new_question` | `17,394` | `17,344` | **`99.7%`** | **`116.3`** (`37.3×`↑) | `5,424.9` | — | ✅ |
| **B** (Full + Prefix Cache) | `repeated_query` | `17,397` | `17,344` | **`99.7%`** | **`109.9`** | `6,804.2` | — | ✅ |
| **C** (RAG + No Prefix Cache) | `cold` / `warm` / `repeat` | `1,679–2,850` | `0` | `0.0%` | `298–542` | `3,878–6,073` | — | ✅ |
| **D** (RAG + Prefix Cache) | `repeated_query` | `2,813` | `2,752` | **`97.8%`** | **`82.7`** | `5,607.9` | — | ✅ |
| **E** (RAG + Prefix + App Cache) | `cold` / `warm` | `1,646–2,813` | `1,600–2,752` | **`97.2–97.8%`** | **`67.4–72.0`** | `4,050–5,596` | — | ✅ |
| **E** (RAG + Prefix + App Cache) | `repeated_query` | `0` | `0` | **`100.0%`** | **`0.1 ms`** | **`0.1 ms`** | ✅ | ✅ |

**Context Scaling (`4K → 32K`, cold prefill on `L4`, `max_model_len=24,576`):**
- `7,011` prompt tokens → **TTFT `1,341.9 ms`**, Total `5,761.9 ms`, `27.1 tok/s`, Citation ✅
- `13,898` prompt tokens → **TTFT `3,206.0 ms`**, Total `8,105.7 ms`, `24.5 tok/s`, Citation ✅
- `target 16,000` (~`27.8K` actual prompt tokens) & `target 32,000` → **`oom_or_context_limit`** (exceeds `24,576` token context limit on 22 GB `L4`).

**When each architecture wins (measured):**
- **Cold / unique documents:** **RAG (`C/D`)** cuts prompt tokens by **6–10×** and TTFT by **8.6–14.4×** (`298–542 ms` vs `4,285–4,638 ms`).
- **Same static corpus, many different questions:** **Full Context + Prefix Cache (`B`)** achieves **`99.7%` KV cache hit** and **`37.3×` TTFT speedup** (`4,339.9 → 116.3 ms`) — nearly matching RAG's TTFT until context exceeds VRAM/model limits.
- **Repeated identical queries:** **RAG + Prefix + App Cache (`E`)** serves answers in **`0.1 ms`** with **`0` LLM tokens**.

---

## Repository Structure

```text
tariflens/
├── src/tariflens/
│   ├── ingestion/     # pdfplumber + PyMuPDF fallback & Document Cache
│   ├── extraction/    # Pydantic schemas, Regex baseline, vLLM client, Evidence Verifier
│   ├── retrieval/     # Section chunker, Multilingual E5, FAISS + IDSelectorArray, Retrieval Cache
│   ├── pipeline/      # Normalizer (AT 20% USt), diff, risk rules, Annual Cost Impact
│   ├── storage/       # SQLite + SQLAlchemy 2.0 (6 tables) & JSONL metrics logger
│   └── api/           # FastAPI (/health, /analyze-diff, /impact)
├── datasets/
│   ├── generator/     # 4-template ReportLab Austrian Preisblatt generator (24 pairs)
│   ├── ground_truth/  # Reference JSONs & manifest.json
│   ├── real_pdfs/     # Holdout real Austrian PDFs (not used for prompt tuning)
│   └── knowledge_base/# ElWOG 2010, E-Control, AGBs, CRM policies (~27.9K tokens)
├── benchmarks/        # eval_contour1.py, report_contour1.py, eval_rag.py, run_ae.py, plot_ae.py
├── notebooks/         # 01_inference_poc.ipynb, 02_eval_contour1_colab.ipynb, 03_benchmark_ae_colab.ipynb
├── tests/             # Local pytest suite (no GPU required)
├── Dockerfile
└── docker-compose.yml
```

---

## Quick Start

### Local Development & Tests (No GPU Required)
```bash
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev,generator,rag]"
python -m datasets.generator.generate
pytest -v
ruff check src tests datasets benchmarks
```

### Run FastAPI Locally or with Docker
```bash
# Local:
uvicorn tariflens.api.app:app --reload

# Docker (CPU API only):
docker compose up --build

# Docker (API + local GPU vLLM profile):
docker compose --profile gpu up --build
```

### Run All GPU Benchmarks in Google Colab
Open [notebooks/03_benchmark_ae_colab.ipynb](notebooks/03_benchmark_ae_colab.ipynb) on an `L4`/`A100` runtime to run both **Contour 1 (`Regex vs Qwen3-4B`)** and **Matrix `A–E` + Context Scaling (`4K → 32K`)** in one session.

---

## Known Limitations
- Synthetic `contour1_llm` (48 PDFs), holdout `real_at_holdout_v1` (9 real Austrian PDFs), and `Matrix A–E` + `4K → 32K` scaling are all measured on Colab `NVIDIA L4` (`22 GB VRAM`). Remaining limitations: small real holdout sample size (`9` PDFs, `6` suppliers), `max_model_len=24,576` cap on a single `L4` (blocking `>24.5K` token full-context prompts), and no OCR / fine-tuning / frontend UI (intentionally excluded to keep scope focused).
- Note on `run_ae.py`: with `L4` (`max_model_len=24,576`), the `A–E` matrix was run with `--full-context-words 7000` (`~17.4K` prompt tokens) so Full Context fits comfortably inside VRAM alongside KV cache.
