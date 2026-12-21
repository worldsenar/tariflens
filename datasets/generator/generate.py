"""CLI entry point to generate the synthetic Austrian Preisblatt dataset."""

from __future__ import annotations

import json
from pathlib import Path

from datasets.generator.scenarios import build_scenarios
from datasets.generator.templates import render_preisblatt_pdf, spec_to_ground_truth

DATASETS_DIR = Path(__file__).resolve().parents[1]
SYNTHETIC_DIR = DATASETS_DIR / "synthetic"
GROUND_TRUTH_DIR = DATASETS_DIR / "ground_truth"


def generate_dataset(
    synthetic_dir: Path = SYNTHETIC_DIR,
    ground_truth_dir: Path = GROUND_TRUTH_DIR,
) -> dict:
    """Generate 48 Austrian PDFs, 24 pair ground-truth JSONs, and manifest.json."""
    synthetic_dir.mkdir(parents=True, exist_ok=True)
    ground_truth_dir.mkdir(parents=True, exist_ok=True)

    scenarios = build_scenarios()
    manifest_pairs: list[dict] = []

    for sc in scenarios:
        v1_pdf = synthetic_dir / f"{sc.pair_id}_v1.pdf"
        v2_pdf = synthetic_dir / f"{sc.pair_id}_v2.pdf"
        render_preisblatt_pdf(sc.v1, v1_pdf)
        render_preisblatt_pdf(sc.v2, v2_pdf)

        v1_rel = f"{synthetic_dir.name}/{v1_pdf.name}"
        v2_rel = f"{synthetic_dir.name}/{v2_pdf.name}"

        gt_payload = {
            "pair_id": sc.pair_id,
            "market": "AT",
            "vat_rate": 0.20,
            "category": sc.category,
            "description": sc.description,
            "expected_zero_diff": sc.expected_zero_diff,
            "v1": {
                "pdf_file": v1_rel,
                "expected": spec_to_ground_truth(sc.v1),
            },
            "v2": {
                "pdf_file": v2_rel,
                "expected": spec_to_ground_truth(sc.v2),
            },
        }
        gt_path = ground_truth_dir / f"{sc.pair_id}.json"
        gt_path.write_text(json.dumps(gt_payload, ensure_ascii=False, indent=2), encoding="utf-8")

        manifest_pairs.append(
            {
                "pair_id": sc.pair_id,
                "category": sc.category,
                "expected_zero_diff": sc.expected_zero_diff,
                "v1_pdf": gt_payload["v1"]["pdf_file"],
                "v2_pdf": gt_payload["v2"]["pdf_file"],
                "ground_truth": f"ground_truth/{sc.pair_id}.json",
                "templates": [sc.v1.template, sc.v2.template],
            }
        )

    manifest = {
        "market": "AT",
        "vat_rate": 0.20,
        "pair_count": len(manifest_pairs),
        "pdf_count": len(manifest_pairs) * 2,
        "pairs": manifest_pairs,
    }
    manifest_path = ground_truth_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest


def main() -> None:
    manifest = generate_dataset()
    print(
        f"Generated {manifest['pdf_count']} PDFs and {manifest['pair_count']} "
        f"ground-truth files (AT, 20% USt) -> {GROUND_TRUTH_DIR / 'manifest.json'}"
    )


if __name__ == "__main__":
    main()
