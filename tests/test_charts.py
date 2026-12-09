"""Chart numbers come from, and match, the metrics files and scores.csv."""
import pytest

from eval import charts

pytestmark = pytest.mark.skipif(
    not (charts.config.OUTPUTS_DIR / "metrics.json").exists() or not (charts.config.OUTPUTS_DIR / "heldout" / "metrics.json").exists(),
    reason="run eval.score for both sets first",
)


def test_chart_1_bars_match_test_set_metrics():
    metrics = charts.load_metrics()
    for mode, by_version in charts.chart_1_data(metrics).items():
        for version, rows in by_version.items():
            for key, n, of, pct in rows:
                block = metrics["versions"][version][mode][key]
                assert (n, of, pct) == (block["n"], block["of"], block["pct"])


def test_chart_2_bars_match_heldout_metrics():
    metrics = charts.load_metrics(heldout=True)
    sections = {key: section for section, key, _ in charts.CHART_2_METRICS}
    for mode, by_version in charts.chart_2_data(metrics).items():
        for version, rows in by_version.items():
            for key, n, of, pct in rows:
                block = metrics[sections[key]][version][mode][key]
                assert (n, of, pct) == (block["n"], block["of"], block["pct"])


def test_titles_use_real_counts_and_no_em_dash():
    test_metrics, heldout = charts.load_metrics(), charts.load_metrics(heldout=True)
    title_1, title_2 = charts.chart_1_title(test_metrics), charts.chart_2_title(heldout)
    for version in charts.VERSIONS:
        recall = test_metrics["versions"][version]["overall"]["danger_sign_recall"]
        assert f"{recall['n']}/{recall['of']}" in title_1
        n = sum(heldout["heldout"][version][m]["danger_recall_HO01_08"]["n"] for m in charts.MODE_TITLES)
        assert f"{version} {n}/" in title_2
    assert "not blind" in title_1
    assert "—" not in title_1 + title_2


def test_chart_3_matches_scores():
    scores = charts.load_scores()
    for version in charts.VERSIONS:
        matrix = charts.chart_3_data(scores, version)
        midwife = [s for s in scores if s["version"] == version and s["mode"] == "midwife"]
        assert matrix.sum() == len(midwife) == 40
        assert int(matrix.trace()) == sum(s["judge_label"] == s["expected"] for s in midwife)
