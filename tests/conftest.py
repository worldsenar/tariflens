"""Shared pytest fixtures."""

from pathlib import Path

import pytest

from datasets.generator.generate import generate_dataset


@pytest.fixture(scope="session", autouse=True)
def ensure_synthetic_dataset() -> None:
    """Generate synthetic Austrian PDFs automatically if not present (e.g. fresh clone)."""
    sample_pdf = Path("datasets/synthetic/at_pair_01_v1.pdf")
    manifest = Path("datasets/ground_truth/manifest.json")
    if not sample_pdf.is_file() or not manifest.is_file():
        generate_dataset()
