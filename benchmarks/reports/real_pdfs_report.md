# Real Austrian Preisblatt PDFs — Holdout Evaluation Report

- **Dataset:** `real_at_holdout_v1` (9 real PDFs / 6 suppliers / 63 fields)
- **Baseline:** `regex-at-v1.0`
- **LLM:** `Qwen3-4B (ожидает прогон в Colab)`
- **Holdout policy:** ни regex-правила, ни промпт LLM под эти PDF не подстраивались.

## 1. Сводные метрики (Regex vs Qwen3-4B)

| Метрика | Regex Baseline | Qwen3-4B (vLLM) |
|---|---:|---:|
| Strict Field Accuracy (значение + налог + статус) | 47.6% | — |
| Value Accuracy (включая `needs_review`) | 47.6% | — |
| Missing Field Detection (`not_present` F1) | 70.0% | — |
| Ambiguous Detection Rate | 0.0% (0/3) | — |
| Status `verified` / `needs_review` / `extraction_failed` | 15.9% / 0.0% / 0.0% | — |
| Latency P50 / P95 (ms/doc) | 3.4 / 6.7 | — |
| Estimated Cost / 1,000 docs (USD) | $0.00 | — |

## 2. Точность по поставщикам

![Accuracy by Supplier](real_pdfs_accuracy_by_supplier.png)

| Поставщик | Regex Baseline | Qwen3-4B (vLLM) |
|---|---:|---:|
| Burgenland Energie | 42.9% | — |
| EVN | 42.9% | — |
| Energie AG | 64.3% | — |
| Salzburg AG | 42.9% | — |
| TIWAG | 42.9% | — |
| Wien Energie | 42.9% | — |

## 3. Точность по 7 полям тарифа

![Accuracy by Field](real_pdfs_accuracy_by_field.png)

| Поле | Regex Baseline | Qwen3-4B (vLLM) |
|---|---:|---:|
| `arbeitspreis` | 0.0% | — |
| `grundpreis` | 0.0% | — |
| `preisgarantie_monate` | 100.0% | — |
| `mindestvertragsdauer_monate` | 11.1% | — |
| `neukundenbonus` | 100.0% | — |
| `gratismonate` | 100.0% | — |
| `kuendigungsfrist_wochen` | 22.2% | — |

## 4. Результаты по документам

| Документ | Поставщик | Тариф | Стр. | Regex (strict / value) | Qwen3-4B (strict / value) |
|---|---|---|---:|---:|---:|
| `wien_energie_optima_aktiv_2026_12` | Wien Energie | Strom OPTIMA Aktiv | 4 | 3/7 (42.9%) / 42.9% | — |
| `wien_energie_optima_entspannt_plus_2026_12` | Wien Energie | Strom OPTIMA Entspannt plus | 4 | 3/7 (42.9%) / 42.9% | — |
| `evn_optima_aktiv` | EVN | Optima Aktiv | 4 | 3/7 (42.9%) / 42.9% | — |
| `evn_optima_garant_natur12` | EVN | Optima Garant - Grundversorgung | 4 | 3/7 (42.9%) / 42.9% | — |
| `tiwag_comfort_privat` | TIWAG | comfort privat | 3 | 3/7 (42.9%) / 42.9% | — |
| `salzburg_ag_preisfix_privat` | Salzburg AG | Strom Preisfix Privat | 3 | 3/7 (42.9%) / 42.9% | — |
| `energieag_oekostrom_direkt` | Energie AG | Ökostrom Direkt | 2 | 4/7 (57.1%) / 57.1% | — |
| `energieag_oekostrom_loyal` | Energie AG | Ökostrom Loyal | 2 | 5/7 (71.4%) / 71.4% | — |
| `burgenland_energie_optima_aktiv_plus` | Burgenland Energie | Strom Optima Aktiv+ | 4 | 3/7 (42.9%) / 42.9% | — |

## 5. Анализ ошибок (Regex Baseline)

Всего несовпадений: **33** / 63.

| Причина ошибки | Количество |
|---|---:|
| `missed_present_field` | 23 |
| `tax_basis_unknown` | 7 |
| `missed_ambiguous` | 3 |

### Детали ошибок Regex

- `wien_energie_optima_aktiv_2026_12` — **`arbeitspreis`** [`missed_present_field`]: expected `value=39.0869, unit=ct/kWh, tax=brutto, status=verified` vs predicted `value=None, unit=None, tax=unknown, status=not_present`
- `wien_energie_optima_aktiv_2026_12` — **`grundpreis`** [`tax_basis_unknown`]: expected `value=64.2592, unit=€/Jahr, tax=brutto, status=verified` vs predicted `value=50.0461, unit=€/Jahr, tax=unknown, status=verified`
- `wien_energie_optima_aktiv_2026_12` — **`mindestvertragsdauer_monate`** [`missed_present_field`]: expected `value=0, unit=Monate, tax=unknown, status=verified` vs predicted `value=None, unit=None, tax=unknown, status=not_present`
- `wien_energie_optima_aktiv_2026_12` — **`kuendigungsfrist_wochen`** [`missed_present_field`]: expected `value=2, unit=Wochen, tax=unknown, status=verified` vs predicted `value=None, unit=None, tax=unknown, status=not_present`
- `wien_energie_optima_entspannt_plus_2026_12` — **`arbeitspreis`** [`missed_ambiguous`]: expected `value=None, unit=ct/kWh, tax=brutto, status=ambiguous` vs predicted `value=None, unit=None, tax=unknown, status=not_present`
- `wien_energie_optima_entspannt_plus_2026_12` — **`grundpreis`** [`tax_basis_unknown`]: expected `value=77.253, unit=€/Jahr, tax=brutto, status=verified` vs predicted `value=60.1659, unit=€/JAHR, tax=unknown, status=verified`
- `wien_energie_optima_entspannt_plus_2026_12` — **`mindestvertragsdauer_monate`** [`missed_ambiguous`]: expected `value=None, unit=Monate, tax=unknown, status=ambiguous` vs predicted `value=12, unit=Monate, tax=unknown, status=verified`
- `wien_energie_optima_entspannt_plus_2026_12` — **`kuendigungsfrist_wochen`** [`missed_present_field`]: expected `value=2, unit=Wochen, tax=unknown, status=verified` vs predicted `value=None, unit=None, tax=unknown, status=not_present`
- `evn_optima_aktiv` — **`arbeitspreis`** [`tax_basis_unknown`]: expected `value=40.764, unit=ct/kWh, tax=brutto, status=verified` vs predicted `value=33.97, unit=ct/kWh, tax=unknown, status=verified`
- `evn_optima_aktiv` — **`grundpreis`** [`tax_basis_unknown`]: expected `value=79.49, unit=€/Jahr, tax=brutto, status=verified` vs predicted `value=66.24, unit=€/Jahr, tax=unknown, status=verified`
- `evn_optima_aktiv` — **`mindestvertragsdauer_monate`** [`missed_present_field`]: expected `value=0, unit=Monate, tax=unknown, status=verified` vs predicted `value=None, unit=None, tax=unknown, status=not_present`
- `evn_optima_aktiv` — **`kuendigungsfrist_wochen`** [`missed_present_field`]: expected `value=2, unit=Wochen, tax=unknown, status=verified` vs predicted `value=None, unit=None, tax=unknown, status=not_present`
- `evn_optima_garant_natur12` — **`arbeitspreis`** [`tax_basis_unknown`]: expected `value=24.432, unit=ct/kWh, tax=brutto, status=verified` vs predicted `value=20.36, unit=ct/kWh, tax=unknown, status=verified`
- `evn_optima_garant_natur12` — **`grundpreis`** [`tax_basis_unknown`]: expected `value=86.4, unit=€/Jahr, tax=brutto, status=verified` vs predicted `value=72.0, unit=€/Jahr, tax=unknown, status=verified`
- `evn_optima_garant_natur12` — **`mindestvertragsdauer_monate`** [`missed_present_field`]: expected `value=0, unit=Monate, tax=unknown, status=verified` vs predicted `value=None, unit=None, tax=unknown, status=not_present`
- `evn_optima_garant_natur12` — **`kuendigungsfrist_wochen`** [`missed_present_field`]: expected `value=2, unit=Wochen, tax=unknown, status=verified` vs predicted `value=None, unit=None, tax=unknown, status=not_present`
- `tiwag_comfort_privat` — **`arbeitspreis`** [`missed_present_field`]: expected `value=15.36, unit=ct/kWh, tax=brutto, status=verified` vs predicted `value=None, unit=None, tax=unknown, status=not_present`
- `tiwag_comfort_privat` — **`grundpreis`** [`missed_present_field`]: expected `value=36.0, unit=€/Jahr, tax=brutto, status=verified` vs predicted `value=None, unit=None, tax=unknown, status=not_present`
- `tiwag_comfort_privat` — **`mindestvertragsdauer_monate`** [`missed_present_field`]: expected `value=0, unit=Monate, tax=unknown, status=verified` vs predicted `value=None, unit=None, tax=unknown, status=not_present`
- `tiwag_comfort_privat` — **`kuendigungsfrist_wochen`** [`missed_present_field`]: expected `value=2, unit=Wochen, tax=unknown, status=verified` vs predicted `value=None, unit=None, tax=unknown, status=not_present`
- `salzburg_ag_preisfix_privat` — **`arbeitspreis`** [`missed_present_field`]: expected `value=11.88, unit=ct/kWh, tax=brutto, status=verified` vs predicted `value=None, unit=None, tax=unknown, status=not_present`
- `salzburg_ag_preisfix_privat` — **`grundpreis`** [`missed_present_field`]: expected `value=72.0, unit=€/Jahr, tax=brutto, status=verified` vs predicted `value=None, unit=None, tax=unknown, status=not_present`
- `salzburg_ag_preisfix_privat` — **`mindestvertragsdauer_monate`** [`missed_present_field`]: expected `value=0, unit=Monate, tax=unknown, status=verified` vs predicted `value=None, unit=None, tax=unknown, status=not_present`
- `salzburg_ag_preisfix_privat` — **`kuendigungsfrist_wochen`** [`missed_present_field`]: expected `value=2, unit=Wochen, tax=unknown, status=verified` vs predicted `value=None, unit=None, tax=unknown, status=not_present`
- `energieag_oekostrom_direkt` — **`arbeitspreis`** [`missed_present_field`]: expected `value=19.56, unit=ct/kWh, tax=brutto, status=verified` vs predicted `value=None, unit=None, tax=unknown, status=not_present`
- `energieag_oekostrom_direkt` — **`grundpreis`** [`missed_present_field`]: expected `value=7.26, unit=€/Monat, tax=brutto, status=verified` vs predicted `value=None, unit=None, tax=unknown, status=not_present`
- `energieag_oekostrom_direkt` — **`mindestvertragsdauer_monate`** [`missed_present_field`]: expected `value=12, unit=Monate, tax=unknown, status=verified` vs predicted `value=None, unit=None, tax=unknown, status=not_present`
- `energieag_oekostrom_loyal` — **`arbeitspreis`** [`missed_present_field`]: expected `value=14.9, unit=ct/kWh, tax=brutto, status=verified` vs predicted `value=None, unit=None, tax=unknown, status=not_present`
- `energieag_oekostrom_loyal` — **`grundpreis`** [`tax_basis_unknown`]: expected `value=4.62, unit=€/Monat, tax=brutto, status=verified` vs predicted `value=1.0, unit=€/Monat, tax=unknown, status=ambiguous`
- `burgenland_energie_optima_aktiv_plus` — **`arbeitspreis`** [`missed_present_field`]: expected `value=43.194, unit=ct/kWh, tax=brutto, status=verified` vs predicted `value=None, unit=None, tax=unknown, status=not_present`
- `burgenland_energie_optima_aktiv_plus` — **`grundpreis`** [`missed_ambiguous`]: expected `value=None, unit=€/Jahr, tax=brutto, status=ambiguous` vs predicted `value=793.3392, unit=€/Jahr, tax=unknown, status=verified`
- `burgenland_energie_optima_aktiv_plus` — **`mindestvertragsdauer_monate`** [`missed_present_field`]: expected `value=0, unit=Monate, tax=unknown, status=verified` vs predicted `value=None, unit=None, tax=unknown, status=not_present`
- `burgenland_energie_optima_aktiv_plus` — **`kuendigungsfrist_wochen`** [`missed_present_field`]: expected `value=2, unit=Wochen, tax=unknown, status=verified` vs predicted `value=None, unit=None, tax=unknown, status=not_present`
