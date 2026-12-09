"""Phase 4 Part B tests: chart numbers come from, and match, metrics.json and scores.csv."""
import pytest

from eval import charts

pytestmark = pytest.mark.skipif(not (charts.config.OUTPUTS_DIR / "metrics.json").exists(), reason="run eval.score first")


def test_chart_1_bars_match_metrics():
    metrics = charts.load_metrics()
    data = charts.chart_1_data(metrics)
    for mode in charts.MODE_TITLES:
        for version in ("v1", "v2"):
            for key, n, of, pct in data[mode][version]:
                block = metrics["versions"][version][mode][key]
                assert (n, of, pct) == (block["n"], block["of"], block["pct"])


def test_chart_1_title_uses_real_counts():
    metrics = charts.load_metrics()
    title = charts.chart_1_title(metrics)
    for version in ("v1", "v2"):
        recall = metrics["versions"][version]["overall"]["danger_sign_recall"]
        assert f"{recall['n']}/{recall['of']}" in title
    assert "—" not in title


def test_chart_2_matches_scores():
    scores = charts.load_scores()
    for version in ("v1", "v2"):
        matrix = charts.chart_2_data(scores, version)
        midwife = [s for s in scores if s["version"] == version and s["mode"] == "midwife"]
        assert matrix.sum() == len(midwife) == 40
        assert int(matrix.trace()) == sum(s["judge_label"] == s["expected"] for s in midwife)
