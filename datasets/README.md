# Datasets Directory

- `generator/` — Python scripts that generate synthetic Austrian `Preisblatt` / `Tarifblatt` PDFs (4 ReportLab templates, 20% USt, `exkl. Netzentgelte, Steuern und Abgaben`, 4-digit AT PLZ) together with exact Ground Truth JSON files.
- `synthetic/` — Generated synthetic PDFs (24 V1/V2 pairs covering German decimal formatting, netto/brutto 20% USt, `€/Monat` vs `€/Jahr`, footnotes, missing fields, `Gratismonate`, `Fixpreis` vs `Float/ÖSPI`, unchanged-content layout shifts, and `ambiguous` conflicts).
- `ground_truth/` — Reference JSON files and `manifest.json` for automated evaluation.
- `real_pdfs/` — Holdout real public Austrian energy tariff PDFs (not used for prompt tuning; to be added separately).
- `knowledge_base/` — Austrian AGB, **ElWOG 2010 (§ 80 / § 76)**, **E-Control** guidelines, and internal CRM operational policies with metadata (`supplier`, `contract_type`, `document_type`, `valid_from`, `valid_until`, `jurisdiction`, `source_priority`) for RAG and Full Context vs RAG benchmarks.
