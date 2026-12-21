# Contour 2 RAG Evaluation Report (Austrian Regulatory Corpus)

- **Embedder:** `intfloat/multilingual-e5-small`
- **Corpus:** 10 docs | 19,218 words | ~27,866 tokens | 111 chunks
- **Index build time:** 12292.5 ms | `min_score=0.85` | `top_k=5`

## Key Metrics

| Метрика | Значение |
|---|---:|
| Recall@3 (answerable) | 100.0% |
| Recall@5 (answerable) | 100.0% |
| MRR@5 | 1.000 |
| Section Citation Hit@5 | 100.0% |
| Metadata Leak Count | 0 |
| Abstention Accuracy (overall) | 100.0% |
| Abstention Recall (unanswerable) | 100.0% |
| False Abstention Rate | 0.0% |
| Answerable score range | `[0.8701, 0.9238]` |
| Unanswerable score range | `[0.7933, 0.8419]` |
| Avg Cold Latency (ms) | 18.146 |
| Avg Cached Latency (ms) | 0.025 |
| Retrieval Cache Hit Rate (2nd pass) | 100.0% |

## Per-Question Summary

| ID | Type | Abstained | Best Score | Top Doc | Top Section | Leaks |
|---|---|---|---:|---|---|---:|
| `q01` | answerable | False | 0.908 | `elwog_2010_statutes` | `§ 80 ElWOG 2010` | 0 |
| `q02` | answerable | False | 0.899 | `elwog_2010_statutes` | `§ 80 Abs. 2 ElWOG 2010` | 0 |
| `q03` | answerable | False | 0.870 | `elwog_2010_statutes` | `§ 76 ElWOG 2010` | 0 |
| `q04` | answerable | False | 0.902 | `elwog_2010_statutes` | `§ 77 ElWOG 2010` | 0 |
| `q05` | answerable | False | 0.901 | `econtrol_guidelines_at` | `EC-01` | 0 |
| `q06` | answerable | False | 0.885 | `econtrol_guidelines_at` | `EC-02` | 0 |
| `q07` | answerable | False | 0.924 | `econtrol_guidelines_at` | `EC-03` | 0 |
| `q08` | answerable | False | 0.916 | `agb_wien_energie_2026` | `WE26-§3 Vertragslaufzeit, Bindungsfrist und Kündigung` | 0 |
| `q09` | answerable | False | 0.903 | `agb_wien_energie_2026` | `WE26-§1 Geltungsbereich und Vertragspartner` | 0 |
| `q10` | answerable | False | 0.886 | `agb_verbund_2026` | `VB26-§1 Geltungsbereich und Vertragspartner` | 0 |
| `q11` | answerable | False | 0.918 | `agb_steiermark_float_2026` | `ST26-§1 Geltungsbereich und Vertragspartner` | 0 |
| `q12` | answerable | False | 0.883 | `crm_policies_at` | `CRM-POL-01` | 0 |
| `q13` | answerable | False | 0.888 | `crm_policies_at` | `CRM-POL-02` | 0 |
| `q14` | answerable | False | 0.910 | `crm_policies_at` | `CRM-POL-03` | 0 |
| `q15` | answerable | False | 0.915 | `crm_policies_at` | `CRM-POL-06` | 0 |
| `u01` | unanswerable | True | 0.842 | `—` | `—` | 0 |
| `u02` | unanswerable | True | 0.833 | `—` | `—` | 0 |
| `u03` | unanswerable | True | — | `—` | `—` | 0 |
| `u04` | unanswerable | True | 0.820 | `—` | `—` | 0 |
| `u05` | unanswerable | True | 0.793 | `—` | `—` | 0 |
