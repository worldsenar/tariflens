# Contour 1 Evaluation Report (Austrian Electricity Tariffs, 20% USt)

- **Dataset:** `synthetic_at_v1` (24 pairs / 48 PDFs / 336 fields)
- **Baseline:** `regex-at-v1.0`
- **LLM:** `Qwen3-4B (ожидает прогон в Colab)`

## 1. Сводные метрики (Regex vs LLM)

| Метрика | Regex Baseline | Qwen3-4B (vLLM) |
|---|---:|---:|
| Field-level Accuracy | 100.0% | — |
| Missing Field Detection (`not_present` F1) | 100.0% | — |
| Ambiguous Detection Rate | 100.0% | — |
| Change Detection Accuracy | 87.5% | — |
| Zero-Diff Accuracy (layout/tax/unit shifts) | 100.0% | — |
| Missed Material Changes | 0 | — |
| Auto-processed Rate (`Prüfung=False`) | 29.2% | — |
| Needs Review Rate (`Prüfung=True`) | 70.8% | — |
| Latency P50 / P95 (ms/doc) | 0.4 / 0.6 | — |
| Estimated Cost / 1,000 docs (USD) | $0.00 | — |

## 2. Устойчивость к 4 шаблонам вёрстки

![Accuracy by Template](contour1_accuracy_by_template.png)

| Шаблон PDF | Regex Baseline | Qwen3-4B (vLLM) |
|---|---:|---:|
| `classic_table` | 100.0% | — |
| `compact_two_page_card` | 100.0% | — |
| `prose_list` | 100.0% | — |
| `two_column_footnotes` | 100.0% | — |

## 3. Точность по 7 полям тарифа

![Accuracy by Field](contour1_accuracy_by_field.png)

| Поле | Regex Baseline | Qwen3-4B (vLLM) |
|---|---:|---:|
| `arbeitspreis` | 100.0% | — |
| `grundpreis` | 100.0% | — |
| `preisgarantie_monate` | 100.0% | — |
| `mindestvertragsdauer_monate` | 100.0% | — |
| `neukundenbonus` | 100.0% | — |
| `gratismonate` | 100.0% | — |
| `kuendigungsfrist_wochen` | 100.0% | — |

## 4. Анализ типовых ошибок (Regex Baseline)

Всего ошибок по полям: **0** / 336.

| Причина ошибки | Количество |
|---|---:|
