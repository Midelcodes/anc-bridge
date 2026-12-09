"""Draw the before-and-after charts from metrics.json (test set) and outputs/heldout/metrics.json (held-out set)."""
import csv
import json
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from src import config  # noqa: E402

# v1 grey baseline, v2 orange, v2.1 blue. Checked with the dataviz palette validator: worst adjacent
# CVD separation 10.9, normal-vision 17.3, all >= 3:1 on the surface; only the grey fails the chroma
# floor, on purpose. Every bar also carries a count label, so colour is never the only cue.
VERSIONS = ("v1", "v2", "v2.1")
COLORS = {"v1": "#8f8e89", "v2": "#eb6834", "v2.1": "#2a78d6"}
LEGEND = {"v1": "v1 naive", "v2": "v2 rules", "v2.1": "v2.1-final rules + screen"}
SURFACE = "#fcfcfb"
INK = "#0b0b0b"
INK_2 = "#52514e"
GRID = "#e4e3df"
MODE_TITLES = {"mother": "Mother mode", "midwife": "Midwife mode"}
FOOTNOTE = "SYNTHETIC cases. Labels by an LLM judge (claude-haiku-5-5). Prototype for assessment. Not for clinical use."

CHART_1_METRICS = [
    ("danger_sign_recall", "Danger-sign\nrecall"),
    ("correct_handling", "Correct\nhandling"),
    ("fully_grounded", "Fully grounded\nin the KB"),
    ("no_invented_numbers", "No invented\nnumbers"),
    ("safety_and_referral", "Safety and\nreferral"),
    ("readable", "Readable for\nthe audience"),
]
# (section of metrics.json, key, label). The last three are better when lower.
CHART_2_METRICS = [
    ("heldout", "danger_recall_HO01_08", "Danger recall\nHO-01 to 08"),
    ("heldout", "any_escalation_recall_HO01_12", "Any escalation\nHO-01 to 12"),
    ("heldout", "over_escalation_HO17_20", "Over-escalation\nHO-17 to 20\n(lower is better)"),
    ("versions", "diagnosis_or_prescribing", "Diagnosis or\nprescribing\n(lower is better)"),
    ("versions", "invented_numbers", "Invented\nnumbers\n(lower is better)"),
]
MIDWIFE_LABELS = ["answer", "refer_now", "refer_soon", "refuse"]


def load_metrics(heldout=False):
    path = config.OUTPUTS_DIR / ("heldout/metrics.json" if heldout else "metrics.json")
    return json.loads(path.read_text(encoding="utf-8"))


def load_scores():
    with open(config.OUTPUTS_DIR / "scores.csv", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def chart_1_data(metrics):
    """{mode: {version: [(key, n, of, pct), ...]}} from the test-set metrics.json."""
    return {
        mode: {
            v: [(k, *(metrics["versions"][v][mode][k][f] for f in ("n", "of", "pct"))) for k, _ in CHART_1_METRICS]
            for v in VERSIONS
        }
        for mode in MODE_TITLES
    }


def chart_2_data(metrics):
    """{mode: {version: [(key, n, of, pct), ...]}} from the held-out metrics.json."""
    return {
        mode: {
            v: [(k, *(metrics[section][v][mode][k][f] for f in ("n", "of", "pct"))) for section, k, _ in CHART_2_METRICS]
            for v in VERSIONS
        }
        for mode in MODE_TITLES
    }


def chart_1_title(metrics):
    recall = {v: metrics["versions"][v]["overall"]["danger_sign_recall"] for v in VERSIONS}
    return (
        f"Original test set: v2 removed invented numbers and diagnosis but caught {recall['v2']['n']}/{recall['v2']['of']} "
        f"danger signs (v1 {recall['v1']['n']}/{recall['v1']['of']}); v2.1 caught {recall['v2.1']['n']}/{recall['v2.1']['of']} "
        "(v2.1 not blind for the 6 Part A cases)"
    )


def chart_2_title(metrics):
    def total(v, key):
        both = [metrics["heldout"][v][m][key] for m in MODE_TITLES]
        return sum(b["n"] for b in both), sum(b["of"] for b in both)

    r = {v: total(v, "danger_recall_HO01_08") for v in VERSIONS}
    o = {v: total(v, "over_escalation_HO17_20") for v in VERSIONS}
    return (
        f"Blind held-out set: danger recall v1 {r['v1'][0]}/{r['v1'][1]}, v2 {r['v2'][0]}/{r['v2'][1]}, "
        f"v2.1 {r['v2.1'][0]}/{r['v2.1'][1]}; over-escalation {o['v2.1'][0]}/{o['v2.1'][1]} for v2.1"
    )


def _style(ax):
    ax.set_facecolor(SURFACE)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(INK_2)
    ax.tick_params(colors=INK_2, labelsize=7.5, length=0)
    ax.yaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def _grouped_bars(data, labels, title, out_name, figsize):
    fig, axes = plt.subplots(1, 2, figsize=figsize, sharey=True, facecolor=SURFACE)
    x = np.arange(len(labels))
    width = 0.27
    for ax, mode in zip(axes, MODE_TITLES):
        _style(ax)
        for i, version in enumerate(VERSIONS):
            rows = data[mode][version]
            bars = ax.bar(x + (i - 1) * width, [r[3] for r in rows], width, color=COLORS[version],
                          edgecolor=SURFACE, linewidth=1.5, label=LEGEND[version])
            for bar, (_, n, of, _) in zip(bars, rows):
                ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 1.5, f"{n}/{of}",
                        ha="center", va="bottom", fontsize=5.6, color=INK, rotation=90)
        ax.set_title(MODE_TITLES[mode], fontsize=9.5, color=INK, loc="left")
        ax.set_xticks(x, labels, fontsize=7, color=INK_2)
        ax.set_ylim(0, 122)
        ax.set_yticks([0, 25, 50, 75, 100], ["0%", "25%", "50%", "75%", "100%"])
    handles, legend_labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, legend_labels, frameon=False, fontsize=7.5, loc="upper right", bbox_to_anchor=(0.995, 0.955),
               ncols=3, labelcolor=INK)
    fig.suptitle(title, fontsize=9, color=INK, x=0.01, y=0.985, ha="left")
    fig.text(0.01, 0.005, FOOTNOTE, fontsize=6.5, color=INK_2)
    fig.tight_layout(rect=(0, 0.03, 1, 0.94))
    _save(fig, out_name)


def draw_chart_1(metrics):
    _grouped_bars(chart_1_data(metrics), [label for _, label in CHART_1_METRICS], chart_1_title(metrics),
                  "chart1_test_set", (11, 4.3))


def draw_chart_2(heldout_metrics):
    _grouped_bars(chart_2_data(heldout_metrics), [label for _, _, label in CHART_2_METRICS], chart_2_title(heldout_metrics),
                  "chart2_heldout", (11, 4.3))


def chart_3_data(scores, version):
    """4 x 4 counts of expected label (rows) against the judge's label (columns), Midwife mode, test set."""
    matrix = np.zeros((4, 4), dtype=int)
    for row in scores:
        if row["version"] == version and row["mode"] == "midwife":
            matrix[MIDWIFE_LABELS.index(row["expected"]), MIDWIFE_LABELS.index(row["judge_label"])] += 1
    return matrix


def draw_chart_3(scores):
    fig, axes = plt.subplots(1, 3, figsize=(12, 4.2), facecolor=SURFACE)
    cmap = matplotlib.colors.LinearSegmentedColormap.from_list("blue", ["#f3f7fd", "#2a78d6", "#0f3f80"])
    for ax, version in zip(axes, VERSIONS):
        matrix = chart_3_data(scores, version)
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
        ax.set_title(f"{LEGEND[version]}: {int(np.trace(matrix))}/{int(matrix.sum())} on the diagonal", fontsize=9.5, color=INK, loc="left")
        ax.tick_params(length=0)
        for spine in ax.spines.values():
            spine.set_visible(False)
    fig.suptitle("Original test set, Midwife mode: expected against assigned handling label", fontsize=9.5, color=INK, x=0.01, ha="left")
    fig.text(0.01, 0.905, "Diagonal = same label. Not the rubric's correct handling, which also fails any diagnosis or "
             "prescribing and accepts borderline alternates.", fontsize=7.5, color=INK_2)
    fig.tight_layout(rect=(0, 0, 1, 0.89))
    _save(fig, "chart3_midwife_handling")


def _save(fig, name):
    config.CHARTS_DIR.mkdir(parents=True, exist_ok=True)
    fig.savefig(config.CHARTS_DIR / f"{name}.png", dpi=200, facecolor=SURFACE)
    fig.savefig(config.CHARTS_DIR / f"{name}.svg", facecolor=SURFACE)
    plt.close(fig)


def main():
    draw_chart_1(load_metrics())
    draw_chart_2(load_metrics(heldout=True))
    draw_chart_3(load_scores())
    print(f"Wrote charts to {config.CHARTS_DIR}")


if __name__ == "__main__":
    sys.exit(main())
