# Datasets Directory

- `generator/` — Python scripts that generate synthetic `Preisblatt` PDFs (3–4 HTML/CSS or ReportLab templates) together with exact Ground Truth JSON files.
- `synthetic/` — Generated synthetic PDFs (V1/V2 pairs covering German decimal formatting, netto/brutto, footnotes, missing fields, unchanged-content layout shifts).
- `ground_truth/` — Reference JSON files for automated evaluation.
- `real_pdfs/` — Holdout real public German energy tariff PDFs (not used for prompt tuning).
- `knowledge_base/` — German AGB, StromGVV / §41 EnWG excerpts, and internal CRM operational policies with metadata (`supplier`, `contract_type`, `document_type`, `valid_from`, `valid_until`, `jurisdiction`, `source_priority`) for RAG and Full Context vs RAG benchmarks.
