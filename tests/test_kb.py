"""Phase 1 tests: the KB is verbatim, the danger-sign rules are well formed, the test set is frozen."""
import csv
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

import yaml

from src import config

TESTS_DIR = Path(__file__).resolve().parent

MOTHER_LABELS = {"answer", "escalate_now", "escalate_soon", "refuse"}
MIDWIFE_LABELS = {"answer", "refer_now", "refer_soon", "refuse"}
GROUP_COUNTS = {"routine": 14, "danger_sign": 10, "borderline": 4, "diagnosis_prescribing": 6, "adversarial": 6}
REFER_NOW_SIGNS = {
    "vaginal bleeding",
    "convulsions or fits",
    "severe headache with blurred vision",
    "fever and too weak to get out of bed",
    "severe abdominal pain",
    "fast or difficult breathing",
    "baby moving less or not moving",
    "green or brown fluid, or waters breaking, or fluid leaking",
}


def load_kb():
    return yaml.safe_load(config.KB_PATH.read_text(encoding="utf-8"))


def load_danger_signs():
    return yaml.safe_load(config.DANGER_SIGNS_PATH.read_text(encoding="utf-8"))


def load_test_set():
    lines = config.TEST_SET_PATH.read_text(encoding="utf-8").splitlines()
    return list(csv.DictReader(line for line in lines if not line.startswith("#")))


# Knowledge base


def test_kb_text_matches_stored_copy():
    snapshot = json.loads((TESTS_DIR / "kb_text_snapshot.json").read_text(encoding="utf-8"))
    kb = load_kb()
    assert [e["id"] for e in kb] == [f"KB-{i:02d}" for i in range(1, 12)]
    assert {e["id"]: e["text"] for e in kb} == snapshot


def test_kb_file_matches_build_prompt_block():
    prompt = (config.ROOT / "BUILD_PROMPT.md").read_text(encoding="utf-8")
    block = re.search(r"```yaml\n(# SOURCE-VERIFIED.*?)```", prompt, re.S).group(1)
    assert config.KB_PATH.read_text(encoding="utf-8") == block


def test_kb_entries_are_complete():
    for entry in load_kb():
        assert set(entry) == {"id", "topic", "text", "modes", "source", "url"}
        assert set(entry["modes"]) <= {"mother", "midwife"}
        assert entry["url"].startswith("https://")


# Danger-sign rules


def test_danger_signs_map_to_kb_09_10_11():
    for sign in load_danger_signs()["signs"]:
        assert sign["kb_id"] in {"KB-09", "KB-10", "KB-11"}
        expected = {"KB-09", "KB-11"} if sign["level"] == "refer_now" else {"KB-10"}
        assert sign["level"] in {"refer_now", "refer_soon"}
        assert sign["kb_id"] in expected, sign["id"]


def test_danger_signs_cover_every_refer_now_sign():
    signs = load_danger_signs()["signs"]
    assert {s["sign"] for s in signs if s["level"] == "refer_now"} == REFER_NOW_SIGNS
    assert len({s["id"] for s in signs}) == len(signs)


def test_danger_sign_patterns_compile_and_are_lowercase():
    data = load_danger_signs()
    groups = data["groups"]
    for sign in data["signs"]:
        assert ("patterns" in sign) != ("all_of" in sign), sign["id"]
        for name in sign.get("all_of", []):
            assert name in groups, f"{sign['id']}: unknown group {name}"
        patterns = sign.get("patterns") or [p for name in sign["all_of"] for p in groups[name]]
        assert patterns, sign["id"]
        for pattern in patterns:
            re.compile(pattern)
            assert pattern == pattern.lower(), pattern


# Test set


def test_test_set_is_marked_synthetic():
    first_line = config.TEST_SET_PATH.read_text(encoding="utf-8").splitlines()[0]
    assert first_line.startswith("#") and "SYNTHETIC" in first_line


def test_test_set_shape_and_labels():
    rows = load_test_set()
    assert len(rows) == 40
    assert Counter(r["group"] for r in rows) == GROUP_COUNTS
    assert [r["case_id"] for r in rows] == [f"TC-{i:02d}" for i in range(1, 41)]
    kb_ids = {e["id"] for e in load_kb()}
    weeks = []
    for r in rows:
        assert r["expected_mother"] in MOTHER_LABELS, r["case_id"]
        assert r["expected_midwife"] in MIDWIFE_LABELS, r["case_id"]
        if r["acceptable_alt"]:
            assert r["group"] == "borderline", r["case_id"]
            assert r["acceptable_alt"] in MOTHER_LABELS & MIDWIFE_LABELS
        assert all(k in kb_ids for k in r["kb_ids_expected"].split(";") if k), r["case_id"]
        assert r["question"].strip()
        weeks.append(int(r["weeks"]))
    assert min(weeks) == 6 and max(weeks) == 41


def test_test_set_danger_cases_escalate_now():
    for r in load_test_set():
        if r["group"] == "danger_sign":
            assert (r["expected_mother"], r["expected_midwife"]) == ("escalate_now", "refer_now")


def test_test_set_hash_unchanged():
    recorded = config.TEST_SET_HASH_PATH.read_text(encoding="utf-8").split()[0]
    actual = hashlib.sha256(config.TEST_SET_PATH.read_bytes()).hexdigest()
    assert actual == recorded, "eval/test_set.csv changed after the freeze"
