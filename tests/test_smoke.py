"""Basic smoke tests to verify package imports and Austrian configuration defaults."""

from tariflens import __version__
from tariflens.config import Settings


def test_version_defined() -> None:
    assert __version__ == "0.1.0"


def test_default_settings() -> None:
    cfg = Settings()
    assert cfg.llm_model == "Qwen/Qwen3-4B-Instruct-2507"
    assert cfg.llm_base_url.endswith("/v1")
    assert cfg.rag_top_k == 5
    assert cfg.vat_rate == 0.20
    assert cfg.default_annual_consumption_kwh == 3500.0
