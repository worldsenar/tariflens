"""Generate Markdown report and Matplotlib charts for Contour 1 evaluation."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


def _pct(val: float | None) -> str:
    if val is None:
        return "—"
    return f"{val * 100:.1f}%"


def _plot_grouped_bar(
    title: str,
    categories: list[str],
    regex_vals: list[float],
    llm_vals: list[float] | None,
    output_path: Path,
) -> Path:
    fig, ax = plt.subplots(figsize=(9, 4.8))
    x = list(range(len(categories)))

    if llm_vals is not None:
        width = 0.36
        bars1 = ax.bar(
            [i - width / 2 for i in x],
            [v * 100 for v in regex_vals],
            width,
            label="Regex Baseline",
            color="#486581",
        )
        bars2 = ax.bar(
            [i + width / 2 for i in x],
            [v * 100 for v in llm_vals],
            width,
            label="Qwen3-4B (vLLM)",
            color="#2B6CB0",
        )
        for bar in list(bars1) + list(bars2):
            h = bar.get_height()
            ax.annotate(
                f"{h:.0f}%",
                xy=(bar.get_x() + bar.get_width() / 2, h),
                xytext=(0, 3),
                textcoords="offset points",
                ha="center",
                va="bottom",
                fontsize=8,
            )
        ax.legend()
    else:
        bars = ax.bar(x, [v * 100 for v in regex_vals], width=0.52, color="#486581")
        for bar in bars:
            h = bar.get_height()
            ax.annotate(
                f"{h:.1f}%",
                xy=(bar.get_x() + bar.get_width() / 2, h),
                xytext=(0, 3),
                textcoords="offset points",
                ha="center",
                va="bottom",
                fontsize=8.5,
            )

    ax.set_title(title, fontsize=12, fontweight="bold")
    ax.set_ylabel("Accuracy (%)")
    ax.set_ylim(0, 112)
    ax.set_xticks(x)
    ax.set_xticklabels(categories, rotation=18, ha="right", fontsize=9)
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    fig.tight_layout()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, dpi=150)
    plt.close(fig)
    return output_path


def generate_report(
    regex_summary: dict[str, Any],
    llm_summary: dict[str, Any] | None = None,
    output_dir: Path = Path("benchmarks/reports"),
) -> dict[str, Path]:
    """Create contour1_report.md and accuracy PNG charts from evaluation JSON summaries."""
    output_dir.mkdir(parents=True, exist_ok=True)

    templates = sorted(regex_summary["accuracy_by_template"].keys())
    r_tpl = [regex_summary["accuracy_by_template"].get(t, 0.0) for t in templates]
    l_tpl = (
        [llm_summary["accuracy_by_template"].get(t, 0.0) for t in templates]
        if llm_summary is not None
        else None
    )
    tpl_chart = _plot_grouped_bar(
        "Contour 1: Field Accuracy by PDF Layout Template (AT)",
        templates,
        r_tpl,
        l_tpl,
        output_dir / "contour1_accuracy_by_template.png",
    )

    fields = list(regex_summary["accuracy_by_field"].keys())
    r_fld = [regex_summary["accuracy_by_field"].get(f, 0.0) for f in fields]
    l_fld = (
        [llm_summary["accuracy_by_field"].get(f, 0.0) for f in fields]
        if llm_summary is not None
        else None
    )
    fld_chart = _plot_grouped_bar(
        "Contour 1: Field Accuracy by Tariff Attribute (AT, 20% USt)",
        fields,
        r_fld,
        l_fld,
        output_dir / "contour1_accuracy_by_field.png",
    )

    def row(label: str, r_val: str, l_val: str) -> str:
        return f"| {label} | {r_val} | {l_val} |"

    l_name = llm_summary["extractor_name"] if llm_summary else "Qwen3-4B (ожидает прогон в Colab)"
    lines = [
        "# Contour 1 Evaluation Report (Austrian Electricity Tariffs, 20% USt)",
        "",
        (
            f"- **Dataset:** `synthetic_at_v1` ({regex_summary['pair_count']} pairs / "
            f"{regex_summary['doc_count']} PDFs / {regex_summary['field_count']} fields)"
        ),
        f"- **Baseline:** `{regex_summary['extractor_name']}`",
        f"- **LLM:** `{l_name}`",
        "",
        "## 1. Сводные метрики (Regex vs LLM)",
        "",
        "| Метрика | Regex Baseline | Qwen3-4B (vLLM) |",
        "|---|---:|---:|",
        row(
            "Field-level Accuracy",
            _pct(regex_summary["field_accuracy"]),
            _pct(llm_summary["field_accuracy"]) if llm_summary else "—",
        ),
        row(
            "Missing Field Detection (`not_present` F1)",
            _pct(regex_summary["missing_field_f1"]),
            _pct(llm_summary["missing_field_f1"]) if llm_summary else "—",
        ),
        row(
            "Ambiguous Detection Rate",
            _pct(regex_summary["ambiguous_detection_rate"]),
            _pct(llm_summary["ambiguous_detection_rate"]) if llm_summary else "—",
        ),
        row(
            "Change Detection Accuracy",
            _pct(regex_summary["change_detection_accuracy"]),
            _pct(llm_summary["change_detection_accuracy"]) if llm_summary else "—",
        ),
        row(
            "Zero-Diff Accuracy (layout/tax/unit shifts)",
            _pct(regex_summary["zero_diff_accuracy"]),
            _pct(llm_summary["zero_diff_accuracy"]) if llm_summary else "—",
        ),
        row(
            "Missed Material Changes",
            str(regex_summary["missed_material_changes"]),
            str(llm_summary["missed_material_changes"]) if llm_summary else "—",
        ),
        row(
            "Auto-processed Rate (`Prüfung=False`)",
            _pct(regex_summary["auto_processed_rate"]),
            _pct(llm_summary["auto_processed_rate"]) if llm_summary else "—",
        ),
        row(
            "Needs Review Rate (`Prüfung=True`)",
            _pct(regex_summary["needs_review_rate"]),
            _pct(llm_summary["needs_review_rate"]) if llm_summary else "—",
        ),
        row(
            "Latency P50 / P95 (ms/doc)",
            f"{regex_summary['p50_latency_ms']:.1f} / {regex_summary['p95_latency_ms']:.1f}",
            f"{llm_summary['p50_latency_ms']:.1f} / {llm_summary['p95_latency_ms']:.1f}"
            if llm_summary
            else "—",
        ),
        row(
            "Estimated Cost / 1,000 docs (USD)",
            f"${regex_summary['estimated_cost_per_1000_docs_usd']:.2f}",
            f"${llm_summary['estimated_cost_per_1000_docs_usd']:.2f}" if llm_summary else "—",
        ),
        "",
        "## 2. Устойчивость к 4 шаблонам вёрстки",
        "",
        "![Accuracy by Template](contour1_accuracy_by_template.png)",
        "",
        "| Шаблон PDF | Regex Baseline | Qwen3-4B (vLLM) |",
        "|---|---:|---:|",
    ]
    for t in templates:
        lines.append(
            row(
                f"`{t}`",
                _pct(regex_summary["accuracy_by_template"].get(t, 0.0)),
                _pct(llm_summary["accuracy_by_template"].get(t, 0.0)) if llm_summary else "—",
            )
        )

    lines.extend(
        [
            "",
            "## 3. Точность по 7 полям тарифа",
            "",
            "![Accuracy by Field](contour1_accuracy_by_field.png)",
            "",
            "| Поле | Regex Baseline | Qwen3-4B (vLLM) |",
            "|---|---:|---:|",
        ]
    )
    for f in fields:
        lines.append(
            row(
                f"`{f}`",
                _pct(regex_summary["accuracy_by_field"].get(f, 0.0)),
                _pct(llm_summary["accuracy_by_field"].get(f, 0.0)) if llm_summary else "—",
            )
        )

    lines.extend(
        [
            "",
            "## 4. Анализ типовых ошибок (Regex Baseline)",
            "",
            (
                f"Всего ошибок по полям: **{regex_summary['error_count']}** / "
                f"{regex_summary['field_count']}."
            ),
            "",
            "| Причина ошибки | Количество |",
            "|---|---:|",
        ]
    )
    for reason, cnt in regex_summary["error_reason_counts"].items():
        lines.append(f"| `{reason}` | {cnt} |")

    if regex_summary.get("sample_errors"):
        lines.extend(["", "### Примеры ошибок", ""])
        for err in regex_summary["sample_errors"][:10]:
            exp = err["expected"]
            pred = err["predicted"]
            lines.append(
                f"- `{err['doc_id']}` (`{err['template']}`) — **`{err['field_name']}`** "
                f"[`{err['reason']}`]: expected `value={exp.get('value')}, "
                f"tax={exp.get('tax_basis')}, status={exp.get('status')}` vs "
                f"predicted `value={pred.get('value')}, tax={pred.get('tax_basis')}, "
                f"status={pred.get('status')}`"
            )

    if llm_summary is not None:
        lines.extend(
            [
                "",
                "## 5. Анализ типовых ошибок (Qwen3-4B)",
                "",
                (
                    f"Всего ошибок по полям: **{llm_summary['error_count']}** / "
                    f"{llm_summary['field_count']}."
                ),
                "",
                "| Причина ошибки | Количество |",
                "|---|---:|",
            ]
        )
        for reason, cnt in llm_summary["error_reason_counts"].items():
            lines.append(f"| `{reason}` | {cnt} |")

    report_path = output_dir / "contour1_report.md"
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return {
        "report_md": report_path,
        "template_chart": tpl_chart,
        "field_chart": fld_chart,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Contour 1 Markdown report and charts.")
    parser.add_argument("--regex", required=True, help="Path to contour1_regex.json")
    parser.add_argument("--llm", default=None, help="Optional path to contour1_llm.json")
    parser.add_argument("--output-dir", default="benchmarks/reports")
    args = parser.parse_args()

    regex_data = json.loads(Path(args.regex).read_text(encoding="utf-8"))
    llm_data = json.loads(Path(args.llm).read_text(encoding="utf-8")) if args.llm else None

    paths = generate_report(regex_data, llm_data, output_dir=Path(args.output_dir))
    for key, path in paths.items():
        print(f"{key}: {path}")


if __name__ == "__main__":
    main()
