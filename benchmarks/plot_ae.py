"""Generate Markdown report and Matplotlib plots for A-E matrix & context scaling."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


def _plot_ae_ttft(ae_data: dict[str, Any], output_path: Path) -> Path:
    configs = ["A", "B", "C", "D", "E"]
    scenarios = ["cold_new_query", "warm_new_question", "repeated_query"]
    lookup = {(r["config_id"], r["scenario"]): r["ttft_ms"] for r in ae_data["records"]}

    fig, ax = plt.subplots(figsize=(9.5, 5))
    x = list(range(len(configs)))
    width = 0.25
    colors = ["#486581", "#2B6CB0", "#2F855A"]

    for idx, (sc, color) in enumerate(zip(scenarios, colors, strict=True)):
        vals = [lookup.get((c, sc), 0.0) for c in configs]
        offset = (idx - 1) * width
        bars = ax.bar([i + offset for i in x], vals, width, label=sc, color=color)
        for bar in bars:
            h = bar.get_height()
            ax.annotate(
                f"{h:.0f}",
                xy=(bar.get_x() + bar.get_width() / 2, h),
                xytext=(0, 2),
                textcoords="offset points",
                ha="center",
                va="bottom",
                fontsize=7.5,
            )

    ax.set_title("Matrix A–E: TTFT (ms) by Workload Scenario", fontsize=12, fontweight="bold")
    ax.set_ylabel("TTFT (ms)")
    ax.set_xticks(x)
    ax.set_xticklabels(configs, fontsize=10)
    ax.legend()
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    fig.tight_layout()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, dpi=150)
    plt.close(fig)
    return output_path


def _plot_cached_ratio(ae_data: dict[str, Any], output_path: Path) -> Path:
    configs = ["A", "B", "C", "D", "E"]
    warm_lookup = {
        r["config_id"]: r["cached_ratio"] * 100.0
        for r in ae_data["records"]
        if r["scenario"] == "warm_new_question"
    }
    rep_lookup = {
        r["config_id"]: r["cached_ratio"] * 100.0
        for r in ae_data["records"]
        if r["scenario"] == "repeated_query"
    }

    fig, ax = plt.subplots(figsize=(8.5, 4.5))
    x = list(range(len(configs)))
    width = 0.34
    ax.bar(
        [i - width / 2 for i in x],
        [warm_lookup.get(c, 0.0) for c in configs],
        width,
        label="warm_new_question",
        color="#2B6CB0",
    )
    ax.bar(
        [i + width / 2 for i in x],
        [rep_lookup.get(c, 0.0) for c in configs],
        width,
        label="repeated_query",
        color="#2F855A",
    )
    ax.set_title("Matrix A–E: Cached Token / App-Cache Ratio (%)", fontsize=12, fontweight="bold")
    ax.set_ylabel("Cached Ratio (%)")
    ax.set_ylim(0, 112)
    ax.set_xticks(x)
    ax.set_xticklabels(configs, fontsize=10)
    ax.legend()
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    fig.tight_layout()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, dpi=150)
    plt.close(fig)
    return output_path


def _plot_scaling_curve(scaling_data: dict[str, Any], output_path: Path) -> Path:
    ok_pts = [p for p in scaling_data["points"] if p["status"] == "ok"]
    oom_pts = [p for p in scaling_data["points"] if p["status"] != "ok"]

    fig, ax = plt.subplots(figsize=(8.5, 4.5))
    if ok_pts:
        xs = [p["prompt_tokens"] or p["target_tokens"] for p in ok_pts]
        ys = [p["ttft_ms"] for p in ok_pts]
        ax.plot(xs, ys, marker="o", linewidth=2.2, color="#2B6CB0", label="Cold TTFT (ms)")
        for x_val, y_val in zip(xs, ys, strict=True):
            ax.annotate(
                f"{y_val:.0f} ms",
                xy=(x_val, y_val),
                xytext=(0, 7),
                textcoords="offset points",
                ha="center",
                fontsize=8,
            )
    for p in oom_pts:
        ax.axvline(p["target_tokens"], color="#C53030", linestyle="--", linewidth=1.4)
        ax.text(
            p["target_tokens"],
            ax.get_ylim()[1] * 0.85,
            "OOM / Limit",
            color="#C53030",
            ha="right",
            rotation=90,
            fontsize=8.5,
        )

    ax.set_title("Context Size Scaling: Prompt Tokens → Cold TTFT", fontsize=12, fontweight="bold")
    ax.set_xlabel("Prompt Tokens")
    ax.set_ylabel("Cold TTFT (ms)")
    ax.grid(True, linestyle="--", alpha=0.4)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    if ok_pts:
        ax.legend()
    fig.tight_layout()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, dpi=150)
    plt.close(fig)
    return output_path


def generate_ae_report(
    ae_data: dict[str, Any],
    scaling_data: dict[str, Any] | None = None,
    output_dir: Path = Path("benchmarks/reports"),
) -> dict[str, Path]:
    """Build Markdown report and PNG charts for Matrix A-E and context scaling."""
    output_dir.mkdir(parents=True, exist_ok=True)
    ttft_chart = _plot_ae_ttft(ae_data, output_dir / "ae_ttft_by_scenario.png")
    cache_chart = _plot_cached_ratio(ae_data, output_dir / "ae_cached_ratio.png")

    result_paths: dict[str, Path] = {
        "ttft_chart": ttft_chart,
        "cache_chart": cache_chart,
    }

    lines = [
        "# Matrix A–E & Context Scaling Report (Austrian KB)",
        "",
        f"- **Model:** `{ae_data['model']}`",
        f"- **Embedder:** `{ae_data['embedder']}`",
        "",
        "## 1. Matrix A–E Results",
        "",
        "![TTFT by Scenario](ae_ttft_by_scenario.png)",
        "![Cached Ratio](ae_cached_ratio.png)",
        "",
        "| Config | Scenario | Prompt Tok | Cached Tok | Cached % | TTFT (ms) | Total (ms) | App Cache | Citation |",
        "|---|---|---:|---:|---:|---:|---:|:---:|:---:|",
    ]
    for r in ae_data["records"]:
        lines.append(
            f"| **{r['config_id']}** ({r['config_label']}) | `{r['scenario']}` | "
            f"{r['prompt_tokens']} | {r['cached_tokens']} | {r['cached_ratio'] * 100:.1f}% | "
            f"{r['ttft_ms']:.1f} | {r['total_latency_ms']:.1f} | "
            f"{'✅' if r['app_cache_hit'] else '—'} | {'✅' if r['citation_hit'] else '—'} |"
        )

    if scaling_data is not None:
        scaling_chart = _plot_scaling_curve(scaling_data, output_dir / "context_scaling_curve.png")
        result_paths["scaling_chart"] = scaling_chart
        lines.extend(
            [
                "",
                "## 2. Context Scaling (`4K → 32K`)",
                "",
                "![Context Scaling Curve](context_scaling_curve.png)",
                "",
                "| Target Tokens | Actual Prompt Tokens | Status | Cold TTFT (ms) | Total (ms) | Tok/s | Citation |",
                "|---:|---:|---|---:|---:|---:|:---:|",
            ]
        )
        for p in scaling_data["points"]:
            ttft = f"{p['ttft_ms']:.1f}" if p["ttft_ms"] is not None else "—"
            tot = f"{p['total_latency_ms']:.1f}" if p["total_latency_ms"] is not None else "—"
            tps = f"{p['tokens_per_second']:.1f}" if p["tokens_per_second"] is not None else "—"
            ptok = str(p["prompt_tokens"]) if p["prompt_tokens"] is not None else "—"
            lines.append(
                f"| {p['target_tokens']} | {ptok} | `{p['status']}` | {ttft} | {tot} | {tps} | "
                f"{'✅' if p['citation_hit'] else '—'} |"
            )

    report_path = output_dir / "ae_report.md"
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    result_paths["report_md"] = report_path
    return result_paths


def main() -> None:
    parser = argparse.ArgumentParser(description="Build A-E matrix report and plots.")
    parser.add_argument("--ae", required=True)
    parser.add_argument("--scaling", default=None)
    parser.add_argument("--output-dir", default="benchmarks/reports")
    args = parser.parse_args()

    ae_data = json.loads(Path(args.ae).read_text(encoding="utf-8"))
    sc_data = json.loads(Path(args.scaling).read_text(encoding="utf-8")) if args.scaling else None
    paths = generate_ae_report(ae_data, sc_data, output_dir=Path(args.output_dir))
    for k, v in paths.items():
        print(f"{k}: {v}")


if __name__ == "__main__":
    main()
