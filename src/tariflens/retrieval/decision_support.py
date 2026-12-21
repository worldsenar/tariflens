"""Evidence-grounded decision support summary with explicit abstention."""

from __future__ import annotations

from pydantic import BaseModel, Field

from tariflens.retrieval.models import RetrievalResult


class DecisionSupportResponse(BaseModel):
    """Contour 2 decision support payload grounded in retrieved regulatory chunks."""

    query: str
    abstained: bool
    abstention_reason: str | None = None
    cited_sections: list[str] = Field(default_factory=list)
    summary: str
    retrieval: RetrievalResult


def build_grounded_decision_summary(retrieval: RetrievalResult) -> DecisionSupportResponse:
    """Build a deterministic citation-backed decision summary (or abstain explicitly)."""
    if retrieval.abstained or not retrieval.hits:
        reason = retrieval.abstention_reason or "insufficient_evidence"
        return DecisionSupportResponse(
            query=retrieval.query,
            abstained=True,
            abstention_reason=reason,
            cited_sections=[],
            summary=(
                "Keine belastbare Grundlage in der gefilterten Wissensbasis gefunden "
                f"(Abstention: {reason}). Bitte den Vorgang manuell prüfen."
            ),
            retrieval=retrieval,
        )

    cited: list[str] = []
    bullets: list[str] = []
    for hit in retrieval.hits:
        meta = hit.chunk.metadata
        cite = f"{meta.doc_id} :: {meta.section_ref}"
        if cite not in cited:
            cited.append(cite)
        excerpt = hit.chunk.text.replace("\n", " ")[:240].strip()
        bullets.append(f"[{hit.rank}] {cite} (score={hit.score:.3f}): {excerpt}...")

    summary = (
        f"Gefundene maßgebliche Quellen ({len(retrieval.hits)} Treffer, "
        f"Filter supplier={retrieval.filters.supplier or 'ALL'}, "
        f"contract_type={retrieval.filters.contract_type or 'ALL'}, "
        f"as_of_date={retrieval.filters.as_of_date or 'offen'}):\n"
        + "\n".join(bullets)
    )
    return DecisionSupportResponse(
        query=retrieval.query,
        abstained=False,
        abstention_reason=None,
        cited_sections=cited,
        summary=summary,
        retrieval=retrieval,
    )
