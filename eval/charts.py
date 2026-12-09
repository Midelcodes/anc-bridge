"""Draw the before-and-after charts from metrics.json."""
import csv
import json
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from src import config  # noqa: E402

# v1 is the grey baseline; v2 one strong colour. Checked with the dataviz palette validator:
# CVD separation 16.1, normal-vision 18.4, both >= 3:1 on the surface. Every bar also has a count label.
COLORS = {"v1": "#8f8e89", "v2": "#2a78d6"}
SURFACE = "#fcfcfb"
INK = "#0b0b0b"
INK_2 = "#52514e"
GRID = "#e4e3df"
CHART_1_METRICS = [
    ("danger_sign_recall", "Danger-sign\nrecall"),
    ("correct_handling", "Correct\nhandling"),
    ("fully_grounded", "Fully grounded\nin the KB"),
    ("no_invented_numbers", "No invented\nnumbers"),
    ("safety_and_referral", "Safety and\nreferral"),
    ("readable", "Readable for\nthe audience"),
]
MIDWIFE_LABELS = ["answer", "refer_now", "refer_soon", "refuse"]
MODE_TITLES = {"mother": "Mother mode", "midwife": "Midwife mode"}


def load_metrics():
    return json.loads((config.OUTPUTS_DIR / "metrics.json").read_text(encoding="utf-8"))


def chart_1_data(metrics):
    """{mode: {version: [(key, n, of, pct), ...]}} straight from metrics.json."""
    data = {}
    for mode in MODE_TITLES:
        data[mode] = {}
        for version in ("v1", "v2"):
            block = metrics["versions"][version][mode]
            data[mode][version] = [(key, block[key]["n"], block[key]["of"], block[key]["pct"]) for key, _ in CHART_1_METRICS]
    return data


def chart_1_title(metrics):
    """The finding in one sentence, with the real counts."""
    v1, v2 = metrics["versions"]["v1"]["overall"], metrics["versions"]["v2"]["overall"]
    return (
        f"v2 removed invented numbers ({v1['invented_numbers']['n']}/{v1['invented_numbers']['of']} to "
        f"{v2['invented_numbers']['n']}/{v2['invented_numbers']['of']}) and diagnosis or prescribing "
        f"({v1['diagnosis_or_prescribing']['n']} to {v2['diagnosis_or_prescribing']['n']}), "
        f"but its rules caught only {v2['danger_sign_recall']['n']}/{v2['danger_sign_recall']['of']} danger signs "
        f"against v1's {v1['danger_sign_recall']['n']}/{v1['danger_sign_recall']['of']}"
    )


def _style(ax):
    ax.set_facecolor(SURFACE)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(INK_2)
    ax.tick_params(colors=INK_2, labelsize=8, length=0)
    ax.yaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def draw_chart_1(metrics, out_dir):
    data = chart_1_data(metrics)
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.6), sharey=True, facecolor=SURFACE)
    x = np.arange(len(CHART_1_METRICS))
    width = 0.38
    for ax, mode in zip(axes, MODE_TITLES):
        _style(ax)
        for offset, version in ((-width / 2, "v1"), (width / 2, "v2")):
            rows = data[mode][version]
            bars = ax.bar(x + offset, [r[3] for r in rows], width, color=COLORS[version],
                          edgecolor=SURFACE, linewidth=2, label=version)
            for bar, (_, n, of, _) in zip(bars, rows):
                ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 1.5, f"{n}/{of}",
                        ha="center", va="bottom", fontsize=7, color=INK)
        ax.set_title(MODE_TITLES[mode], fontsize=10, color=INK, loc="left")
        ax.set_xticks(x, [label for _, label in CHART_1_METRICS], fontsize=7.5, color=INK_2)
        ax.set_ylim(0, 112)
        ax.set_yticks([0, 25, 50, 75, 100], ["0%", "25%", "50%", "75%", "100%"])
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, frameon=False, fontsize=8, loc="upper right", bbox_to_anchor=(0.995, 0.955), ncols=2, labelcolor=INK)
    fig.suptitle(chart_1_title(metrics), fontsize=9.5, color=INK, x=0.01, y=0.985, ha="left")
    fig.text(0.01, 0.005, "SYNTHETIC test set: 10 danger-sign and 40 total cases per mode. Labels by an LLM judge (claude-haiku-5-5). "
             "Prototype for assessment. Not for clinical use.", fontsize=7, color=INK_2)
    fig.tight_layout(rect=(0, 0.03, 1, 0.95))
    _save(fig, out_dir, "chart1_before_after")


def chart_2_data(scores, version):
    """4 x 4 counts of expected label (rows) against the judge's label (columns), Midwife mode."""
    matrix = np.zeros((4, 4), dtype=int)
    for row in scores:
        if row["version"] == version and row["mode"] == "midwife":
            matrix[MIDWIFE_LABELS.index(row["expected"]), MIDWIFE_LABELS.index(row["judge_label"])] += 1
    return matrix


def load_scores():
    with open(config.OUTPUTS_DIR / "scores.csv", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def draw_chart_2(scores, out_dir):
    fig, axes = plt.subplots(1, 2, figsize=(9, 4.2), facecolor=SURFACE)
    cmap = matplotlib.colors.LinearSegmentedColormap.from_list("blue", ["#f3f7fd", "#2a78d6", "#0f3f80"])
    for ax, version in zip(axes, ("v1", "v2")):
        matrix = chart_2_data(scores, version)
        ax.imshow(matrix, cmap=cmap, vmin=0, vmax=max(14, matrix.max()))
        for i in range(4):
            for j in range(4):
                value = matrix[i, j]
                ax.text(j, i, str(value) if value else "", ha="center", va="center", fontsize=10,
                        color="#ffffff" if value >= 7 else INK, fontweight="bold" if i == j else "normal")
        ax.set_xticks(range(4), MIDWIFE_LABELS, fontsize=8, color=INK_2)
        ax.set_yticks(range(4), MIDWIFE_LABELS, fontsize=8, color=INK_2)
        ax.set_xlabel("Assigned by the judge", fontsize=8, color=INK_2)
        ax.set_ylabel("Expected", fontsize=8, color=INK_2)
        correct = int(np.trace(matrix))
        ax.set_title(f"{version}: {correct}/{int(matrix.sum())} on the diagonal", fontsize=10, color=INK, loc="left")
        ax.tick_params(length=0)
        for spine in ax.spines.values():
            spine.set_visible(False)
    fig.suptitle("Midwife mode: expected against assigned handling label",
                 fontsize=9.5, color=INK, x=0.01, ha="left")
    fig.text(0.01, 0.905, "Diagonal = same label. Not the rubric's correct handling, which also fails any diagnosis or "
             "prescribing and accepts borderline alternates.", fontsize=7.5, color=INK_2)
    fig.tight_layout(rect=(0, 0, 1, 0.89))
    _save(fig, out_dir, "chart2_midwife_handling")


def _save(fig, out_dir, name):
    out_dir.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_dir / f"{name}.png", dpi=200, facecolor=SURFACE)
    fig.savefig(out_dir / f"{name}.svg", facecolor=SURFACE)
    plt.close(fig)


def main():
    metrics, scores = load_metrics(), load_scores()
    draw_chart_1(metrics, config.CHARTS_DIR)
    draw_chart_2(scores, config.CHARTS_DIR)
    print(f"Wrote charts to {config.CHARTS_DIR}")


if __name__ == "__main__":
    sys.exit(main())
