"""Structured JSONL logger for technical inference metrics (no PII or document text)."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from pydantic import BaseModel, Field


def _utc_iso() -> str:
    return datetime.now(UTC).isoformat()


class MetricLogEntry(BaseModel):
    """Single technical metric line written to inference_metrics.jsonl."""

    request_id: str
    timestamp: str = Field(default_factory=_utc_iso)
    model: str
    prompt_version: str | None = None
    input_tokens: int = 0
    cached_tokens: int = 0
    output_tokens: int = 0
    ttft_ms: float = 0.0
    total_latency_ms: float = 0.0
    tokens_per_second: float = 0.0
    validation_status: str = "ok"
    error_type: str | None = None
    gpu_memory_mb: float | None = None


class JsonlMetricsLogger:
    """Append-only JSONL technical logger."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)

    def log(self, entry: MetricLogEntry) -> None:
        """Append one validated metric entry as a single JSON line."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        line = entry.model_dump_json()
        with self.path.open("a", encoding="utf-8") as fp:
            fp.write(line + "\n")

    def read_all(self) -> list[MetricLogEntry]:
        """Read and validate all entries from the JSONL file."""
        if not self.path.is_file():
            return []
        entries: list[MetricLogEntry] = []
        with self.path.open("r", encoding="utf-8") as fp:
            for line in fp:
                stripped = line.strip()
                if stripped:
                    entries.append(MetricLogEntry.model_validate_json(stripped))
        return entries
