"""OpenAI-compatible vLLM extractor for Austrian tariff sheets with retry & verification."""

from __future__ import annotations

import json
import re
import time
from typing import Any

from openai import OpenAI
from pydantic import ValidationError

from tariflens.extraction.evidence_verifier import verify_extraction
from tariflens.extraction.schemas import (
    TARIFF_FIELD_NAMES,
    ExtractedField,
    FieldStatus,
    InferenceMetrics,
    TariffExtraction,
)
from tariflens.ingestion.models import ParsedDocument

PROMPT_VERSION = "at-extract-v1.0"

_SYSTEM_PROMPT = """Du bist ein präziser Extraktions-Assistent für österreichische Strom-Preisblätter (AT, 20 % USt., ElWOG 2010).
Extrahiere alle Felder ausschließlich aus dem bereitgestellten Dokument als valides JSON ohne Markdown-Codeblock.

Erwartetes JSON-Schema:
{
  "supplier": "<Name oder null>",
  "tariff_name": "<Name oder null>",
  "valid_from": "<TT.MM.JJJJ oder null>",
  "pricing_model": "<Fixpreis | Float/ÖSPI | null>",
  "arbeitspreis": <Feldobjekt>,
  "grundpreis": <Feldobjekt>,
  "preisgarantie_monate": <Feldobjekt>,
  "mindestvertragsdauer_monate": <Feldobjekt>,
  "neukundenbonus": <Feldobjekt>,
  "gratismonate": <Feldobjekt>,
  "kuendigungsfrist_wochen": <Feldobjekt>
}

Jedes Feldobjekt hat genau diese Schlüssel:
{
  "value": <Zahl mit Punkt (z.B. 18.5) oder null>,
  "unit": "<ct/kWh | €/Monat | €/Jahr | Monate | € | Wochen | null>",
  "tax_basis": "brutto | netto | unknown",
  "source_page": <1-basierte Seitenzahl oder null>,
  "source_text": "<EXAKTES wörtliches Zitat aus dem Dokument oder null>",
  "status": "verified | not_present | ambiguous"
}

Regeln:
- Synonyme beachten: Energiepreis/Verbrauchspreis -> arbeitspreis; Grundpauschale -> grundpreis; Bindungsfrist -> mindestvertragsdauer_monate ("ohne Bindung" -> value 0); Wechselbonus/Online-Bonus -> neukundenbonus.
- Wenn ein Feld im Dokument nicht vorkommt: value=null, unit=null, tax_basis="unknown", source_page=null, source_text=null, status="not_present".
- Wenn ein Feld widersprüchliche Werte enthält (z.B. Haupttext vs. Fußnote): status="ambiguous".
- Erfinde niemals Werte oder Zitate.
"""

_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE | re.MULTILINE)


def _strip_code_fences(raw_text: str) -> str:
    return _FENCE_RE.sub("", raw_text.strip()).strip()


def _build_failed_extraction(error_msg: str) -> TariffExtraction:
    failed_fields = {
        name: ExtractedField(
            status=FieldStatus.EXTRACTION_FAILED,
            verification_note=error_msg,
        )
        for name in TARIFF_FIELD_NAMES
    }
    return TariffExtraction(**failed_fields, raw_warnings=[error_msg])


class LLMTariffExtractor:
    """Extracts structured Austrian tariff fields via an OpenAI-compatible vLLM endpoint."""

    def __init__(
        self,
        base_url: str = "http://localhost:8000/v1",
        api_key: str = "not-needed-for-local",
        model: str = "Qwen/Qwen3-4B-Instruct-2507",
        client: Any | None = None,
        max_tokens: int = 1024,
    ) -> None:
        self.model = model
        self.max_tokens = max_tokens
        self.prompt_version = PROMPT_VERSION
        self.client = client if client is not None else OpenAI(base_url=base_url, api_key=api_key)

    def _call_chat(self, messages: list[dict[str, str]]) -> tuple[str, InferenceMetrics]:
        t0 = time.perf_counter()
        ttft_ms: float | None = None
        chunks: list[str] = []
        usage: Any = None

        stream = self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=0.0,
            max_tokens=self.max_tokens,
            stream=True,
            stream_options={"include_usage": True},
        )

        for chunk in stream:
            choices = getattr(chunk, "choices", None) or []
            if choices:
                delta = getattr(choices[0], "delta", None)
                content = getattr(delta, "content", None) if delta is not None else None
                if content:
                    if ttft_ms is None:
                        ttft_ms = (time.perf_counter() - t0) * 1000.0
                    chunks.append(content)
            if getattr(chunk, "usage", None) is not None:
                usage = chunk.usage

        total_ms = (time.perf_counter() - t0) * 1000.0
        prompt_tokens = getattr(usage, "prompt_tokens", 0) or 0 if usage else 0
        completion_tokens = getattr(usage, "completion_tokens", 0) or 0 if usage else 0
        cached_tokens = 0
        if usage is not None:
            details = getattr(usage, "prompt_tokens_details", None)
            if details is not None:
                cached_tokens = getattr(details, "cached_tokens", 0) or 0

        gen_time_s = max((total_ms - (ttft_ms or total_ms)) / 1000.0, 1e-6)
        tps = completion_tokens / gen_time_s if completion_tokens else 0.0

        metrics = InferenceMetrics(
            model=self.model,
            ttft_ms=round(ttft_ms or total_ms, 2),
            total_latency_ms=round(total_ms, 2),
            prompt_tokens=prompt_tokens,
            cached_tokens=cached_tokens,
            completion_tokens=completion_tokens,
            tokens_per_second=round(tps, 2),
        )
        return "".join(chunks), metrics

    def extract_with_metrics(
        self, doc: ParsedDocument
    ) -> tuple[TariffExtraction, InferenceMetrics]:
        """Run extraction with 1 automatic validation retry and Evidence Verification."""
        messages: list[dict[str, str]] = [
            {"role": "system", "content": _SYSTEM_PROMPT},
            {"role": "user", "content": doc.full_text},
        ]

        last_error = ""
        total_metrics = InferenceMetrics(model=self.model)

        for attempt in range(2):
            raw_text, call_metrics = self._call_chat(messages)
            total_metrics.ttft_ms = call_metrics.ttft_ms if attempt == 0 else total_metrics.ttft_ms
            total_metrics.total_latency_ms = round(
                total_metrics.total_latency_ms + call_metrics.total_latency_ms, 2
            )
            total_metrics.prompt_tokens += call_metrics.prompt_tokens
            total_metrics.cached_tokens += call_metrics.cached_tokens
            total_metrics.completion_tokens += call_metrics.completion_tokens
            total_metrics.tokens_per_second = call_metrics.tokens_per_second
            total_metrics.retries = attempt

            cleaned = _strip_code_fences(raw_text)
            try:
                payload = json.loads(cleaned)
                parsed = TariffExtraction.model_validate(payload)
                total_metrics.validation_status = "ok" if attempt == 0 else "ok_after_retry"
                verified = verify_extraction(parsed, doc)
                return verified, total_metrics
            except (json.JSONDecodeError, ValidationError, ValueError) as exc:
                last_error = f"{type(exc).__name__}: {exc}"
                if attempt == 0:
                    messages.append({"role": "assistant", "content": raw_text})
                    messages.append(
                        {
                            "role": "user",
                            "content": (
                                "Deine vorherige Antwort war kein gültiges JSON gemäß Schema. "
                                f"Fehler: {last_error}\n"
                                "Gib jetzt ausschließlich das korrigierte JSON ohne Markdown zurück."
                            ),
                        }
                    )

        total_metrics.validation_status = "extraction_failed"
        return _build_failed_extraction(last_error), total_metrics

    def extract(self, doc: ParsedDocument) -> TariffExtraction:
        """Convenience method returning only the verified TariffExtraction."""
        extraction, _ = self.extract_with_metrics(doc)
        return extraction
