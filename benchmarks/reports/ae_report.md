# Matrix A–E & Context Scaling Report (Austrian KB)

- **Model:** `Qwen/Qwen3-4B-Instruct-2507`
- **Embedder:** `intfloat/multilingual-e5-small`

## 1. Matrix A–E Results

![TTFT by Scenario](ae_ttft_by_scenario.png)
![Cached Ratio](ae_cached_ratio.png)

| Config | Scenario | Prompt Tok | Cached Tok | Cached % | TTFT (ms) | Total (ms) | App Cache | Citation |
|---|---|---:|---:|---:|---:|---:|:---:|:---:|
| **A** (Full + No Prefix Cache) | `cold_new_query` | 17434 | 0 | 0.0% | 4637.6 | 11318.1 | — | ✅ |
| **A** (Full + No Prefix Cache) | `warm_new_question` | 17429 | 0 | 0.0% | 4285.4 | 9596.2 | — | ✅ |
| **A** (Full + No Prefix Cache) | `repeated_query` | 17431 | 0 | 0.0% | 4316.9 | 11013.6 | — | ✅ |
| **B** (Full + Prefix Cache) | `cold_new_query` | 17397 | 0 | 0.0% | 4339.9 | 10994.5 | — | ✅ |
| **B** (Full + Prefix Cache) | `warm_new_question` | 17394 | 17344 | 99.7% | 116.3 | 5424.9 | — | ✅ |
| **B** (Full + Prefix Cache) | `repeated_query` | 17397 | 17344 | 99.7% | 109.9 | 6804.2 | — | ✅ |
| **C** (RAG + No Prefix Cache) | `cold_new_query` | 2850 | 0 | 0.0% | 542.3 | 6072.6 | — | ✅ |
| **C** (RAG + No Prefix Cache) | `warm_new_question` | 1679 | 0 | 0.0% | 298.1 | 3877.6 | — | ✅ |
| **C** (RAG + No Prefix Cache) | `repeated_query` | 2846 | 0 | 0.0% | 529.6 | 6062.2 | — | ✅ |
| **D** (RAG + Prefix Cache) | `cold_new_query` | 2813 | 0 | 0.0% | 501.0 | 6031.1 | — | ✅ |
| **D** (RAG + Prefix Cache) | `warm_new_question` | 1646 | 0 | 0.0% | 290.4 | 4278.2 | — | ✅ |
| **D** (RAG + Prefix Cache) | `repeated_query` | 2813 | 2752 | 97.8% | 82.7 | 5607.9 | — | ✅ |
| **E** (RAG + Prefix + App Cache) | `cold_new_query` | 2813 | 2752 | 97.8% | 72.0 | 5596.0 | — | ✅ |
| **E** (RAG + Prefix + App Cache) | `warm_new_question` | 1646 | 1600 | 97.2% | 67.4 | 4049.9 | — | ✅ |
| **E** (RAG + Prefix + App Cache) | `repeated_query` | 0 | 0 | 100.0% | 0.1 | 0.1 | ✅ | ✅ |

## 2. Context Scaling (`4K → 32K`)

![Context Scaling Curve](context_scaling_curve.png)

| Target Tokens | Actual Prompt Tokens | Status | Cold TTFT (ms) | Total (ms) | Tok/s | Citation |
|---:|---:|---|---:|---:|---:|:---:|
| 4000 | 7011 | `ok` | 1341.9 | 5761.9 | 27.1 | ✅ |
| 8000 | 13898 | `ok` | 3206.0 | 8105.7 | 24.5 | ✅ |
| 16000 | — | `oom_or_context_limit` | — | — | — | — |
| 32000 | — | `oom_or_context_limit` | — | — | — | — |
