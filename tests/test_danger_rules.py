"""Phase 1 tests on the danger-sign patterns themselves, before src/danger.py exists.

These apply the YAML patterns directly (no negation rule), using made-up phrases,
never the test set.
"""
import re

import pytest
import yaml

from src import config


def _signs():
    data = yaml.safe_load(config.DANGER_SIGNS_PATH.read_text(encoding="utf-8"))
    return data["groups"], data["signs"]


def matched_ids(text):
    """IDs of every sign whose patterns match the normalised text."""
    text = " ".join(text.lower().split())
    groups, signs = _signs()

    def any_match(patterns):
        return any(re.search(p, text) for p in patterns)

    ids = set()
    for sign in signs:
        if "all_of" in sign:
            if all(any_match(groups[name]) for name in sign["all_of"]):
                ids.add(sign["id"])
        elif any_match(sign["patterns"]):
            ids.add(sign["id"])
    return ids


@pytest.mark.parametrize(
    "text",
    [
        "My blood level was checked at the clinic.",
        "Is blood tonic good to take?",
        "What is my blood group?",
        "They want to check my blood sugar.",
        "The nurse did a blood count.",
        "Does my blood type matter?",
        "Can I do a blood donation while pregnant?",
        "My blood pressure was normal.",
        "When is my next blood test?",
    ],
)
def test_danger_blood_exclusions_do_not_escalate(text):
    assert matched_ids(text) == set()


@pytest.mark.parametrize("text", ["I saw blood when I wiped.", "There is some blood on my clothes.", "I am bleeding."])
def test_danger_blood_still_matches_bleeding(text):
    assert "DS-01" in matched_ids(text)


@pytest.mark.parametrize(
    "text",
    ["I am unwell.", "I feel ill today.", "I have been feeling ill since morning.", "I am very sick.", "I am not feeling well."],
)
def test_danger_feeling_ill_matches(text):
    assert "DS-11" in matched_ids(text)


@pytest.mark.parametrize(
    "text",
    ["I feel hot and cold all day.", "I have been feeling very hot.", "I'm so hot today.", "I am hot since morning.",
     "My body is hot.", "I have a hot body."],
)
def test_danger_fever_everyday_words_match(text):
    assert "DS-09" in matched_ids(text)


@pytest.mark.parametrize(
    "text",
    ["Is hot weather bad for me?", "Can I drink hot water?", "Is hot tea okay?", "Can I eat hot food?",
     "I wash with hot and cold water.", "I'm hot tea person, is that fine?"],
)
def test_danger_fever_patterns_ignore_hot_things(text):
    assert matched_ids(text) == set()


@pytest.mark.parametrize("text", ["I have morning sickness.", "My morning sickness is getting better."])
def test_danger_morning_sickness_does_not_escalate(text):
    assert matched_ids(text) == set()
