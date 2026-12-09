"""Phase 5 tests: README, memo and app text follow the rules, and their numbers trace to the results."""
import re

import pytest
import yaml

from memo import build_memo
from src import config, prompts

ROOT = config.ROOT
EM_DASH = "—"
USER_FACING = ["README.md", "memo/memo_template.md", "memo/memo.md", "app/app.py", "src/prompts.py", "COMPLIANCE.md"]
NEEDS_RESULTS = pytest.mark.skipif(
    not (config.OUTPUTS_DIR / "heldout" / "metrics.json").exists(), reason="run eval.score for both sets first"
)


@pytest.mark.parametrize("path", USER_FACING)
def test_no_em_dashes_in_user_facing_text(path):
    file = ROOT / path
    if file.exists():
        assert EM_DASH not in file.read_text(encoding="utf-8"), path


def test_readme_states_not_for_clinical_use_and_synthetic_data():
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "Not for clinical use." in text and "synthetic" in text.lower()
    assert "The LLM can raise caution, never lower it." in text


def test_readme_kb_table_is_verbatim():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    for entry in yaml.safe_load(config.KB_PATH.read_text(encoding="utf-8")):
        assert f"| {entry['id']} | {entry['topic']} |" in readme and entry["text"] in readme and entry["url"] in readme


def test_readme_names_only_tests_that_exist():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    named = set(re.findall(r"`(test_\w+)`", readme))
    defined = set()
    for file in (ROOT / "tests").glob("test_*.py"):
        defined |= set(re.findall(r"^def (test_\w+)", file.read_text(encoding="utf-8"), re.M))
    assert named and named <= defined, sorted(named - defined)


@NEEDS_RESULTS
def test_readme_results_block_matches_metrics():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    block = readme.split(build_memo.README_START, 1)[1].split(build_memo.README_END, 1)[0].strip()
    assert block == build_memo.results_markdown().strip()


@NEEDS_RESULTS
def test_memo_fills_and_every_number_traces():
    template = build_memo.TEMPLATE.read_text(encoding="utf-8")
    text = build_memo.fill(template, build_memo.values(), include_chart_3=False)
    assert "{{" not in text
    assert build_memo.untraceable_numbers(text) == []
    assert "Not for clinical use." in text


@NEEDS_RESULTS
def test_memo_number_check_catches_an_invented_number():
    assert build_memo.untraceable_numbers("v2.1 caught 17/20 danger signs in 9,876 ms.") == ["9,876"]
    assert build_memo.untraceable_numbers("KB-09, HO-18, TC-16, v2.1-final and claude-haiku-5-5 are names.") == []


def test_memo_has_the_five_brief_sections():
    template = build_memo.TEMPLATE.read_text(encoding="utf-8")
    for heading in ["## Use case and usefulness", "## Before and after results", "## Design choices and trade-offs",
                    "## Limitations", "## Infrastructure to scale"]:
        assert heading in template


def test_app_banner_text():
    app = (ROOT / "app" / "app.py").read_text(encoding="utf-8")
    assert 'BANNER = "Prototype for assessment. Not for clinical use. Do not enter real names or health information."' in app
    assert EM_DASH not in prompts.FOOTERS["mother"] + prompts.FOOTERS["midwife"]
