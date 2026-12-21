"""Tests for LLMTariffExtractor using a mocked OpenAI-compatible streaming client."""

import json
from types import SimpleNamespace

from tariflens.extraction import FieldStatus, LLMTariffExtractor
from tariflens.ingestion import PageContent, ParsedDocument


def _stream_chunks(text: str, prompt_tokens: int = 100, cached_tokens: int = 64):
    mid = max(1, len(text) // 2)
    parts = [text[:mid], text[mid:]]
    chunks = [
        SimpleNamespace(
            choices=[SimpleNamespace(delta=SimpleNamespace(content=p))],
            usage=None,
        )
        for p in parts
        if p
    ]
    chunks.append(
        SimpleNamespace(
            choices=[],
            usage=SimpleNamespace(
                prompt_tokens=prompt_tokens,
                completion_tokens=40,
                prompt_tokens_details=SimpleNamespace(cached_tokens=cached_tokens),
            ),
        )
    )
    return iter(chunks)


class _FakeClient:
    def __init__(self, responses: list[str]) -> None:
        self.responses = list(responses)
        self.calls = 0
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        text = self.responses[self.calls]
        self.calls += 1
        return _stream_chunks(text)


def _sample_doc() -> ParsedDocument:
    text = "Arbeitspreis: 18,00 ct/kWh brutto (inkl. 20 % USt.)"
    return ParsedDocument(
        doc_hash="h",
        parser_version="p",
        source_path="sample.pdf",
        num_pages=1,
        pages=[PageContent(page_number=1, text=text)],
        full_text=f"[Seite 1]\n{text}",
    )


def _valid_json_payload(quote: str = "Arbeitspreis: 18,00 ct/kWh brutto (inkl. 20 % USt.)") -> str:
    return json.dumps(
        {
            "supplier": "Wien Energie (Muster)",
            "tariff_name": "Optima Fix",
            "valid_from": "01.01.2026",
            "pricing_model": "Fixpreis",
            "arbeitspreis": {
                "value": 18.0,
                "unit": "ct/kWh",
                "tax_basis": "brutto",
                "source_page": 1,
                "source_text": quote,
                "status": "verified",
            },
            "grundpreis": {"status": "not_present"},
            "preisgarantie_monate": {"status": "not_present"},
            "mindestvertragsdauer_monate": {"status": "not_present"},
            "neukundenbonus": {"status": "not_present"},
            "gratismonate": {"status": "not_present"},
            "kuendigungsfrist_wochen": {"status": "not_present"},
        }
    )


def test_llm_extractor_strips_fences_collects_metrics_and_verifies() -> None:
    fake = _FakeClient([f"```json\n{_valid_json_payload()}\n```"])
    extractor = LLMTariffExtractor(client=fake)
    ext, metrics = extractor.extract_with_metrics(_sample_doc())

    assert fake.calls == 1
    assert ext.arbeitspreis.status == FieldStatus.VERIFIED
    assert metrics.cached_tokens == 64
    assert metrics.retries == 0
    assert metrics.validation_status == "ok"


def test_llm_extractor_retries_once_on_invalid_json() -> None:
    fake = _FakeClient(["not json at all", _valid_json_payload()])
    extractor = LLMTariffExtractor(client=fake)
    ext, metrics = extractor.extract_with_metrics(_sample_doc())

    assert fake.calls == 2
    assert ext.arbeitspreis.status == FieldStatus.VERIFIED
    assert metrics.retries == 1
    assert metrics.validation_status == "ok_after_retry"


def test_llm_extractor_marks_extraction_failed_after_two_bad_outputs() -> None:
    fake = _FakeClient(["broken 1", "broken 2"])
    extractor = LLMTariffExtractor(client=fake)
    ext, metrics = extractor.extract_with_metrics(_sample_doc())

    assert fake.calls == 2
    assert ext.arbeitspreis.status == FieldStatus.EXTRACTION_FAILED
    assert metrics.validation_status == "extraction_failed"
    assert len(ext.raw_warnings) == 1


def test_llm_extractor_downgrades_fabricated_quote_via_verifier() -> None:
    fake = _FakeClient([_valid_json_payload(quote="FAKE QUOTE 18,00")])
    extractor = LLMTariffExtractor(client=fake)
    ext, _ = extractor.extract_with_metrics(_sample_doc())

    assert ext.arbeitspreis.status == FieldStatus.NEEDS_REVIEW
