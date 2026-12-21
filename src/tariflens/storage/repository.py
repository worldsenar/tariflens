"""Repository wrapping SQLite + SQLAlchemy 2.0 persistence for TarifLens."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from tariflens.extraction.schemas import TariffExtraction
from tariflens.ingestion.models import ParsedDocument
from tariflens.pipeline.workflow import ComparisonReport
from tariflens.storage.metrics_logger import MetricLogEntry
from tariflens.storage.models import (
    Base,
    BenchmarkRunRecord,
    ComparisonResultRecord,
    DocumentRecord,
    DocumentVersionRecord,
    ExtractionRecord,
    InferenceMetricRecord,
    utcnow,
)


def _ensure_sqlite_parent_dir(database_url: str) -> None:
    if not database_url.startswith("sqlite:///"):
        return
    raw_path = database_url.removeprefix("sqlite:///")
    if raw_path in ("", ":memory:"):
        return
    Path(raw_path).parent.mkdir(parents=True, exist_ok=True)


class TarifLensRepository:
    """High-level storage repository for documents, comparisons, and benchmark metrics."""

    def __init__(self, database_url: str = "sqlite:///./data/tariflens.db") -> None:
        self.database_url = database_url
        _ensure_sqlite_parent_dir(database_url)
        self.engine = create_engine(database_url, future=True)
        self._session_factory = sessionmaker(bind=self.engine, expire_on_commit=False)

    def init_db(self) -> None:
        """Create all tables if they do not exist."""
        Base.metadata.create_all(self.engine)

    def _session(self) -> Session:
        return self._session_factory()

    def save_document_version(
        self,
        doc: ParsedDocument,
        version_label: str,
        supplier: str | None = None,
        tariff_name: str | None = None,
        valid_from: str | None = None,
        market: str = "AT",
    ) -> int:
        """Create a document + version row (or reuse existing document by supplier/tariff)."""
        with self._session() as session:
            document: DocumentRecord | None = None
            if supplier or tariff_name:
                stmt = select(DocumentRecord).where(
                    DocumentRecord.supplier == supplier,
                    DocumentRecord.tariff_name == tariff_name,
                    DocumentRecord.market == market,
                )
                document = session.scalar(stmt)
            if document is None:
                document = DocumentRecord(
                    supplier=supplier,
                    tariff_name=tariff_name,
                    market=market,
                )
                session.add(document)
                session.flush()

            version = DocumentVersionRecord(
                document_id=document.id,
                version_label=version_label,
                source_path=doc.source_path,
                doc_hash=doc.doc_hash,
                parser_version=doc.parser_version,
                num_pages=doc.num_pages,
                valid_from=valid_from,
            )
            session.add(version)
            session.commit()
            return version.id

    def save_extraction(
        self,
        document_version_id: int,
        extractor_name: str,
        extraction: TariffExtraction,
        prompt_version: str | None = None,
    ) -> int:
        """Persist a structured TariffExtraction record."""
        with self._session() as session:
            record = ExtractionRecord(
                document_version_id=document_version_id,
                extractor_name=extractor_name,
                prompt_version=prompt_version,
                payload_json=extraction.model_dump_json(),
                has_review_required=extraction.has_review_required(),
            )
            session.add(record)
            session.commit()
            return record.id

    def save_comparison(
        self,
        pair_id: str,
        v1_extraction_id: int,
        v2_extraction_id: int,
        report: ComparisonReport,
    ) -> int:
        """Persist a ComparisonReport linked to V1/V2 extractions."""
        with self._session() as session:
            record = ComparisonResultRecord(
                pair_id=pair_id,
                v1_extraction_id=v1_extraction_id,
                v2_extraction_id=v2_extraction_id,
                has_changes=report.has_changes,
                pruefung_erforderlich=report.cost_impact.pruefung_erforderlich,
                delta_first_year_eur=report.cost_impact.delta_first_year_eur,
                delta_recurring_eur=report.cost_impact.delta_recurring_eur,
                risk_flags_json=json.dumps(
                    [f.model_dump(mode="json") for f in report.risk_flags], ensure_ascii=False
                ),
                diffs_json=json.dumps(
                    [d.model_dump(mode="json") for d in report.diffs], ensure_ascii=False
                ),
            )
            session.add(record)
            session.commit()
            return record.id

    def start_benchmark_run(
        self,
        run_name: str,
        extractor_name: str,
        dataset_name: str = "synthetic_at_v1",
    ) -> int:
        """Create a new BenchmarkRunRecord and return its ID."""
        with self._session() as session:
            run = BenchmarkRunRecord(
                run_name=run_name,
                extractor_name=extractor_name,
                dataset_name=dataset_name,
            )
            session.add(run)
            session.commit()
            return run.id

    def finish_benchmark_run(self, benchmark_run_id: int, summary: dict[str, Any]) -> None:
        """Mark a benchmark run completed and store its JSON summary."""
        with self._session() as session:
            run = session.get(BenchmarkRunRecord, benchmark_run_id)
            if run is None:
                raise ValueError(f"BenchmarkRun {benchmark_run_id} not found.")
            run.completed_at = utcnow()
            run.summary_json = json.dumps(summary, ensure_ascii=False)
            session.commit()

    def save_inference_metric(
        self,
        entry: MetricLogEntry,
        benchmark_run_id: int | None = None,
    ) -> int:
        """Persist a single technical metric row."""
        with self._session() as session:
            record = InferenceMetricRecord(
                benchmark_run_id=benchmark_run_id,
                request_id=entry.request_id,
                model=entry.model,
                prompt_version=entry.prompt_version,
                input_tokens=entry.input_tokens,
                cached_tokens=entry.cached_tokens,
                output_tokens=entry.output_tokens,
                ttft_ms=entry.ttft_ms,
                total_latency_ms=entry.total_latency_ms,
                tokens_per_second=entry.tokens_per_second,
                validation_status=entry.validation_status,
                error_type=entry.error_type,
                gpu_memory_mb=entry.gpu_memory_mb,
            )
            session.add(record)
            session.commit()
            return record.id

    def list_benchmark_runs(self) -> list[BenchmarkRunRecord]:
        """Return all benchmark runs ordered newest first."""
        with self._session() as session:
            stmt = select(BenchmarkRunRecord).order_by(BenchmarkRunRecord.id.desc())
            return list(session.scalars(stmt).all())

    def get_inference_metrics(
        self, benchmark_run_id: int | None = None
    ) -> list[InferenceMetricRecord]:
        """Return stored inference metrics, optionally filtered by benchmark_run_id."""
        with self._session() as session:
            stmt = select(InferenceMetricRecord)
            if benchmark_run_id is not None:
                stmt = stmt.where(InferenceMetricRecord.benchmark_run_id == benchmark_run_id)
            stmt = stmt.order_by(InferenceMetricRecord.id.asc())
            return list(session.scalars(stmt).all())
