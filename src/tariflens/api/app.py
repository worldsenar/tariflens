"""FastAPI application exposing /health, /analyze-diff, and /impact."""

from __future__ import annotations

import tempfile
import time
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, File, Form, HTTPException, UploadFile

from tariflens import __version__
from tariflens.api.schemas import (
    AnalyzeDiffResponse,
    HealthResponse,
    ImpactRequest,
    ImpactResponse,
)
from tariflens.config import settings
from tariflens.extraction import LLMTariffExtractor, RegexTariffExtractor
from tariflens.ingestion import DocumentCache
from tariflens.pipeline import analyze_tariff_pair, format_report_summary
from tariflens.retrieval import (
    MetadataFilter,
    MetadataFilteredFAISSIndex,
    MultilingualE5Embedder,
    RetrievalCache,
    build_grounded_decision_summary,
    load_corpus_chunks,
)

DEFAULT_KB_DIR = Path("datasets/knowledge_base")


def _build_default_rag_index() -> MetadataFilteredFAISSIndex:
    chunks, corpus_hash = load_corpus_chunks(DEFAULT_KB_DIR)
    embedder = MultilingualE5Embedder(model_name=settings.embedding_model)
    cache = RetrievalCache() if settings.enable_retrieval_cache else None
    return MetadataFilteredFAISSIndex(
        embedder=embedder,
        chunks=chunks,
        corpus_hash=corpus_hash,
        cache=cache,
    )


def create_app(
    regex_extractor: RegexTariffExtractor | None = None,
    llm_extractor: LLMTariffExtractor | None = None,
    rag_index: MetadataFilteredFAISSIndex | None = None,
    doc_cache: DocumentCache | None = None,
) -> FastAPI:
    """Create a configured FastAPI instance with injectable dependencies for testing."""
    app = FastAPI(
        title="TarifLens API",
        version=__version__,
        description=(
            "Evidence-grounded Austrian electricity tariff comparison (20% USt) "
            "and metadata-filtered regulatory decision support (ElWOG 2010 / E-Control)."
        ),
    )

    state: dict = {
        "regex": regex_extractor or RegexTariffExtractor(),
        "llm": llm_extractor,
        "rag": rag_index,
        "doc_cache": doc_cache
        if doc_cache is not None
        else (DocumentCache(settings.document_cache_dir) if settings.enable_document_cache else None),
    }

    def get_llm() -> LLMTariffExtractor:
        if state["llm"] is None:
            state["llm"] = LLMTariffExtractor(
                base_url=settings.llm_base_url,
                api_key=settings.llm_api_key,
                model=settings.llm_model,
            )
        return state["llm"]

    def get_rag() -> MetadataFilteredFAISSIndex:
        if state["rag"] is None:
            state["rag"] = _build_default_rag_index()
        return state["rag"]

    @app.get("/health", response_model=HealthResponse)
    def health() -> HealthResponse:
        rag = state["rag"]
        return HealthResponse(
            status="ok",
            version=__version__,
            market="AT",
            vat_rate=settings.vat_rate,
            llm_model=settings.llm_model,
            rag_loaded=rag is not None,
            rag_chunk_count=len(rag.chunks) if rag is not None else 0,
        )

    @app.post("/analyze-diff", response_model=AnalyzeDiffResponse)
    async def analyze_diff(
        v1_pdf: Annotated[UploadFile, File()],
        v2_pdf: Annotated[UploadFile, File()],
        extractor: Annotated[Literal["regex", "llm"], Form()] = "regex",
        annual_consumption_kwh: Annotated[float, Form()] = settings.default_annual_consumption_kwh,
        vat_rate: Annotated[float, Form()] = settings.vat_rate,
    ) -> AnalyzeDiffResponse:
        v1_bytes = await v1_pdf.read()
        v2_bytes = await v2_pdf.read()
        if not v1_bytes.startswith(b"%PDF") or not v2_bytes.startswith(b"%PDF"):
            raise HTTPException(
                status_code=400,
                detail="Both v1_pdf and v2_pdf must be valid PDF files.",
            )

        selected_extractor = state["regex"] if extractor == "regex" else get_llm()
        extractor_label = (
            selected_extractor.name if extractor == "regex" else f"llm:{selected_extractor.model}"
        )

        # Write to closed temp files before pdfplumber reads them (Windows-safe).
        with tempfile.TemporaryDirectory() as tmpdir:
            p1 = Path(tmpdir) / (v1_pdf.filename or "v1.pdf")
            p2 = Path(tmpdir) / (v2_pdf.filename or "v2.pdf")
            p1.write_bytes(v1_bytes)
            p2.write_bytes(v2_bytes)
            report = analyze_tariff_pair(
                p1,
                p2,
                extractor=selected_extractor,
                annual_consumption_kwh=annual_consumption_kwh,
                vat_rate=vat_rate,
                cache=state["doc_cache"],
            )

        return AnalyzeDiffResponse(
            has_changes=report.has_changes,
            pruefung_erforderlich=report.cost_impact.pruefung_erforderlich,
            v1_cache_hit=report.v1_cache_hit,
            v2_cache_hit=report.v2_cache_hit,
            extractor=extractor_label,
            diffs=report.diffs,
            risk_flags=report.risk_flags,
            cost_impact=report.cost_impact,
            summary_text=format_report_summary(report),
        )

    @app.post("/impact", response_model=ImpactResponse)
    def impact(req: ImpactRequest) -> ImpactResponse:
        index = get_rag()
        flt = MetadataFilter(
            supplier=req.supplier,
            contract_type=req.contract_type,
            document_type=req.document_type,
            jurisdiction=req.jurisdiction,
            as_of_date=req.as_of_date,
            include_global_all=req.include_global_all,
        )
        t0 = time.perf_counter()
        retrieval = index.search(
            req.query,
            filters=flt,
            top_k=req.top_k,
            min_score=req.min_score,
            use_cache=settings.enable_retrieval_cache,
        )
        decision = build_grounded_decision_summary(retrieval)
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 3)

        return ImpactResponse(
            query=decision.query,
            abstained=decision.abstained,
            abstention_reason=decision.abstention_reason,
            cited_sections=decision.cited_sections,
            summary=decision.summary,
            cache_hit=retrieval.cache_hit,
            index_version=retrieval.index_version,
            latency_ms=latency_ms,
            hits=retrieval.hits,
        )

    return app


app = create_app()
