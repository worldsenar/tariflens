# Real Austrian Electricity Tariff PDFs (Holdout Set)

9 real public Austrian `Preisblatt` / `Produktblatt` PDFs from 6 regional suppliers, annotated manually in [`manifest.json`](manifest.json) for honest **Regex vs. Qwen3-4B** evaluation (`real_at_holdout_v1`).

> **Holdout Policy:** Do **not** tune regex rules (`regex_extractor.py`), LLM prompts (`llm_extractor.py`), or the Evidence Verifier (`evidence_verifier.py`) on these files — keep them strictly as an unseen holdout benchmark.

## Collected Documents (downloaded `2026-12-21`)

| File | Supplier | Tariff | Pages | Model | Source |
|---|---|---|---:|---|---|
| `wien_energie_optima_aktiv_2026_12.pdf` | Wien Energie | Strom OPTIMA Aktiv | 4 | Float/Index (ÖSPI) | [PDF](https://dokumente.wienenergie.at/wp-content/uploads/preisblatt-optima-aktiv-strom-wien.pdf?we_doc_token=50f3708db8) |
| `wien_energie_optima_entspannt_plus_2026_12.pdf` | Wien Energie | Strom OPTIMA Entspannt plus | 4 | Fixpreis (2 options) | [PDF](https://dokumente.wienenergie.at/wp-content/uploads/preisblatt-optima-entspannt-plus-strom-wien.pdf?we_doc_token=3410b86f00) |
| `evn_optima_aktiv.pdf` | EVN | Optima Aktiv | 4 | Float/Index (ÖSPI/VPI) | [PDF](https://www.evn.at/getmedia/0dd1d53a-14d2-4316-a39f-5b7babbb88df/B913_Preisblatt_Strom_Optima_Aktiv.pdf) |
| `evn_optima_garant_natur12.pdf` | EVN | Optima Garant - Grundversorgung | 4 | Fixpreis (12M guarantee) | [PDF](https://www.evn.at/getmedia/2943a147-b289-43ab-b094-22cf092f09be/B427_Preisblatt_Strom_Optima_Garant_Natur12_Grundversorgung.pdf) |
| `tiwag_comfort_privat.pdf` | TIWAG | comfort privat | 3 | Standard (§ 21 ElWG) | [PDF](https://www.tiwag.at/uploads/tx_bh/3125/2612_tiwag_comfort_privat_produkt_und_preisblatt.pdf) |
| `salzburg_ag_preisfix_privat.pdf` | Salzburg AG | Strom Preisfix Privat | 3 | Fixpreis (until 30.06.2028) | [PDF](https://www.salzburg-ag.at/content/dam/web18/dokumente/strom/Produktblaetter/Produktblatt_Strom_Preisfix_Privat.pdf) |
| `energieag_oekostrom_direkt.pdf` | Energie AG | Ökostrom Direkt | 2 | Fixpreis (60 Gratistage) | [PDF](https://www.energieag.at/globalassets/fotoware/2026/4/preisblatt_okostromdirekt.pdf) |
| `energieag_oekostrom_loyal.pdf` | Energie AG | Ökostrom Loyal | 2 | Fixpreis (options) | [PDF](https://www.energieag.at/globalassets/fotoware/2026/4/preisblatt_okostromloyal.pdf) |
| `burgenland_energie_optima_aktiv_plus.pdf` | Burgenland Energie | Strom Optima Aktiv+ | 4 | Float/Index (typo S.1 vs S.4) | [PDF](https://durchblicker.at/downloads/strom/energieburgenland/Preisblatt_EnergieBurgenland_OptimaAktivPlus.pdf) |

### Why These PDFs Are Valuable for Benchmarking
- **Real layout diversity:** 2-column glued text (`Energie AG`), split-header tables (`TIWAG`), 4-number single-line tables (`Salzburg AG`), blank middle pages (`EVN`).
- **Real Austrian terminology & nuances:** `Verbrauchspreis` instead of `Arbeitspreis`, `Grundentgelt`, `Keine Vertragsbindung`, spelled-out `zwei Wochen` / `14 Tagen`, `Gratistage` instead of `Gratismonate`, and Vienna `7% Gebrauchsabgabe + 20% USt`.
- **Real `ambiguous` cases:** `Wien Energie OPTIMA Entspannt plus` (two mutually exclusive binding options) and `Burgenland Energie Optima Aktiv+` (genuine supplier typo: `79,3339 EUR/Jahr brutto` on page 1 vs `793,3392 netto / 952,0070 brutto` on page 4).

## Evaluation Command
```bash
python -m benchmarks.eval_real --extractor regex --output benchmarks/reports/real_pdfs_regex.json
python -m benchmarks.report_real --regex benchmarks/reports/real_pdfs_regex.json
```
