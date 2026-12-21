"""Generate Markdown report and Matplotlib charts for real Austrian PDFs holdout eval."""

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
    ax.set_ylabel("Strict Accuracy (%)")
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


def generate_real_report(
    regex_summary: dict[str, Any],
    llm_summary: dict[str, Any] | None = None,
    output_dir: Path = Path("benchmarks/reports"),
) -> dict[str, Path]:
    """Create real_pdfs_report.md and accuracy PNG charts from real-PDF JSON summaries."""
    output_dir.mkdir(parents=True, exist_ok=True)

    suppliers = sorted(regex_summary["accuracy_by_supplier"].keys())
    r_sup = [regex_summary["accuracy_by_supplier"].get(s, 0.0) for s in suppliers]
    l_sup = (
        [llm_summary["accuracy_by_supplier"].get(s, 0.0) for s in suppliers]
        if llm_summary is not None
        else None
    )
    sup_chart = _plot_grouped_bar(
        "Real AT Holdout PDFs: Strict Accuracy by Supplier",
        suppliers,
        r_sup,
        l_sup,
        output_dir / "real_pdfs_accuracy_by_supplier.png",
    )

    fields = list(regex_summary["accuracy_by_field"].keys())
    r_fld = [regex_summary["accuracy_by_field"].get(f, 0.0) for f in fields]
    l_fld = (
        [llm_summary["accuracy_by_field"].get(f, 0.0) for f in fields]
        if llm_summary is not None
        else None
    )
    fld_chart = _plot_grouped_bar(
        "Real AT Holdout PDFs: Strict Accuracy by Tariff Field",
        fields,
        r_fld,
        l_fld,
        output_dir / "real_pdfs_accuracy_by_field.png",
    )

    def row(label: str, r_val: str, l_val: str) -> str:
        return f"| {label} | {r_val} | {l_val} |"

    l_name = llm_summary["extractor_name"] if llm_summary else "Qwen3-4B (ожидает прогон в Colab)"
    llm_by_doc = (
        {d["doc_id"]: d for d in llm_summary.get("per_document", [])}
        if llm_summary is not None
        else {}
    )

    lines = [
        "# Real Austrian Preisblatt PDFs — Holdout Evaluation Report",
        "",
        (
            f"- **Dataset:** `{regex_summary.get('dataset_name', 'real_at_holdout_v1')}` "
            f"({regex_summary['doc_count']} real PDFs / {len(suppliers)} suppliers / "
            f"{regex_summary['field_count']} fields)"
        ),
        f"- **Baseline:** `{regex_summary['extractor_name']}`",
        f"- **LLM:** `{l_name}`",
        "- **Holdout policy:** ни regex-правила, ни промпт LLM под эти PDF не подстраивались.",
        "",
        "## 1. Сводные метрики (Regex vs Qwen3-4B)",
        "",
        "| Метрика | Regex Baseline | Qwen3-4B (vLLM) |",
        "|---|---:|---:|",
        row(
            "Strict Field Accuracy (значение + налог + статус)",
            _pct(regex_summary["field_accuracy"]),
            _pct(llm_summary["field_accuracy"]) if llm_summary else "—",
        ),
        row(
            "Value Accuracy (включая `needs_review`)",
            _pct(regex_summary["value_accuracy_incl_review"]),
            _pct(llm_summary["value_accuracy_incl_review"]) if llm_summary else "—",
        ),
        row(
            "Missing Field Detection (`not_present` F1)",
            _pct(regex_summary["missing_field_f1"]),
            _pct(llm_summary["missing_field_f1"]) if llm_summary else "—",
        ),
        row(
            "Ambiguous Detection Rate",
            f"{_pct(regex_summary['ambiguous_detection_rate'])} "
            f"({regex_summary['ambiguous_detected']}/{regex_summary['ambiguous_total']})",
            f"{_pct(llm_summary['ambiguous_detection_rate'])} "
            f"({llm_summary['ambiguous_detected']}/{llm_summary['ambiguous_total']})"
            if llm_summary
            else "—",
        ),
        row(
            "Status `verified` / `needs_review` / `extraction_failed`",
            f"{_pct(regex_summary['verified_rate'])} / "
            f"{_pct(regex_summary['needs_review_rate'])} / "
            f"{_pct(regex_summary['extraction_failed_rate'])}",
            f"{_pct(llm_summary['verified_rate'])} / "
            f"{_pct(llm_summary['needs_review_rate'])} / "
            f"{_pct(llm_summary['extraction_failed_rate'])}"
            if llm_summary
            else "—",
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
        "## 2. Точность по поставщикам",
        "",
        "![Accuracy by Supplier](real_pdfs_accuracy_by_supplier.png)",
        "",
        "| Поставщик | Regex Baseline | Qwen3-4B (vLLM) |",
        "|---|---:|---:|",
    ]
    for s in suppliers:
        lines.append(
            row(
                s,
                _pct(regex_summary["accuracy_by_supplier"].get(s, 0.0)),
                _pct(llm_summary["accuracy_by_supplier"].get(s, 0.0)) if llm_summary else "—",
            )
        )

    lines.extend(
        [
            "",
            "## 3. Точность по 7 полям тарифа",
            "",
            "![Accuracy by Field](real_pdfs_accuracy_by_field.png)",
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
            "## 4. Результаты по документам",
            "",
            "| Документ | Поставщик | Тариф | Стр. | Regex (strict / value) | Qwen3-4B (strict / value) |",
            "|---|---|---|---:|---:|---:|",
        ]
    )
    for d in regex_summary.get("per_document", []):
        r_str = f"{d['strict_correct']}/{d['field_count']} ({_pct(d['strict_accuracy'])}) / {_pct(d['value_accuracy'])}"
        ld = llm_by_doc.get(d["doc_id"])
        l_str = (
            f"{ld['strict_correct']}/{ld['field_count']} ({_pct(ld['strict_accuracy'])}) / {_pct(ld['value_accuracy'])}"
            if ld
            else "—"
        )
        lines.append(
            f"| `{d['doc_id']}` | {d['supplier']} | {d['tariff_name']} | {d['pages']} | {r_str} | {l_str} |"
        )

    lines.extend(
        [
            "",
            "## 5. Анализ ошибок (Regex Baseline)",
            "",
            (
                f"Всего несовпадений: **{regex_summary['error_count']}** / "
                f"{regex_summary['field_count']}."
            ),
            "",
            "| Причина ошибки | Количество |",
            "|---|---:|",
        ]
    )
    for reason, cnt in regex_summary["error_reason_counts"].items():
        lines.append(f"| `{reason}` | {cnt} |")

    if regex_summary.get("errors"):
        lines.extend(["", "### Детали ошибок Regex", ""])
        for err in regex_summary["errors"]:
            exp = err["expected"]
            pred = err["predicted"]
            lines.append(
                f"- `{err['doc_id']}` — **`{err['field_name']}`** [`{err['reason']}`]: "
                f"expected `value={exp.get('value')}, unit={exp.get('unit')}, "
                f"tax={exp.get('tax_basis')}, status={exp.get('status')}` vs "
                f"predicted `value={pred.get('value')}, unit={pred.get('unit')}, "
                f"tax={pred.get('tax_basis')}, status={pred.get('status')}`"
            )

    if llm_summary is not None:
        lines.extend(
            [
                "",
                "## 6. Анализ ошибок (Qwen3-4B)",
                "",
                (
                    f"Всего несовпадений: **{llm_summary['error_count']}** / "
                    f"{llm_summary['field_count']}."
                ),
                "",
                "| Причина ошибки | Количество |",
                "|---|---:|",
            ]
        )
        for reason, cnt in llm_summary["error_reason_counts"].items():
            lines.append(f"| `{reason}` | {cnt} |")

        if llm_summary.get("errors"):
            lines.extend(["", "### Детали ошибок Qwen3-4B", ""])
            for err in llm_summary["errors"]:
                exp = err["expected"]
                pred = err["predicted"]
                lines.append(
                    f"- `{err['doc_id']}` — **`{err['field_name']}`** [`{err['reason']}`]: "
                    f"expected `value={exp.get('value')}, unit={exp.get('unit')}, "
                    f"tax={exp.get('tax_basis')}, status={exp.get('status')}` vs "
                    f"predicted `value={pred.get('value')}, unit={pred.get('unit')}, "
                    f"tax={pred.get('tax_basis')}, status={pred.get('status')}`"
                )

    report_path = output_dir / "real_pdfs_report.md"
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return {
        "report_md": report_path,
        "supplier_chart": sup_chart,
        "field_chart": fld_chart,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Build real-PDF holdout report and charts.")
    parser.add_argument("--regex", required=True, help="Path to real_pdfs_regex.json")
    parser.add_argument("--llm", default=None, help="Optional path to real_pdfs_llm.json")
    parser.add_argument("--output-dir", default="benchmarks/reports")
    args = parser.parse_args()

    regex_data = json.loads(Path(args.regex).read_text(encoding="utf-8"))
    llm_data = json.loads(Path(args.llm).read_text(encoding="utf-8")) if args.llm else None

    paths = generate_real_report(regex_data, llm_data, output_dir=Path(args.output_dir))
    for key, path in paths.items():
        print(f"{key}: {path}")


if __name__ == "__main__":
    main()
