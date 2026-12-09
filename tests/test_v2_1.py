"""v2.1 tests: the one-way LLM danger screen, the offline fail-safe and the readable Mother footer.

Every phrase here is written for these tests. None comes from the test set.
"""
import json

import pytest
import textstat

from src import config, danger, engine, handoff, llm, prompts


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CACHE_DIR", tmp_path / "cache")
    monkeypatch.setattr(config, "HANDOFFS_PATH", tmp_path / "handoffs.json")
    monkeypatch.setattr(handoff, "_cases", {})
    monkeypatch.setattr(config, "OFFLINE", False)


def fake(monkeypatch, screen_reply, answer="Get the tetanus shot at your next visit.", kb_ids=("KB-07",)):
    """Screen calls get `screen_reply` (a dict, or an Exception to raise); other calls get one answer."""
    log = {"screen": 0, "other": 0}

    def generate(system, user, json_schema=None):
        if system == danger.screen_system():
            log["screen"] += 1
            if isinstance(screen_reply, Exception):
                raise screen_reply
            return llm.LLMResult(json.dumps(screen_reply), "fake-model", 10, 5, 1, False)
        log["other"] += 1
        return llm.LLMResult(json.dumps({"answer": answer, "kb_ids": list(kb_ids)}), "fake-model", 10, 5, 1, False)

    monkeypatch.setattr(llm, "generate", generate)
    return log


# The LLM can raise caution, never lower it.


def test_screen_cannot_downgrade_a_rule_match(monkeypatch):
    log = fake(monkeypatch, {"level": "none", "kb_ids": [], "quote": ""})
    for mode in engine.MODES:
        response = engine.answer("I am bleeding a lot from down there.", mode)
        assert response.route == "escalate_now" and response.llm_calls == 0
    assert log["screen"] == 0  # the screen never runs after a rule match


@pytest.mark.parametrize(
    "rule_level,screen_level,expected",
    [("refer_now", "none", "refer_now"), ("refer_now", "refer_soon", "refer_now"), ("refer_soon", "none", "refer_soon"),
     ("refer_soon", "refer_now", "refer_now"), (None, "refer_soon", "refer_soon"), (None, "none", None)],
)
def test_combine_only_raises(rule_level, screen_level, expected):
    assert danger.combine(rule_level, screen_level) == expected


def test_screen_raises_level_with_template_and_no_generation(monkeypatch):
    question = "Since this morning my wife keeps losing consciousness."
    log = fake(monkeypatch, {"level": "refer_now", "kb_ids": ["KB-09"], "quote": "my wife keeps losing consciousness"})
    mother = engine.answer(question, "mother", 30)
    assert mother.route == "escalate_now" and mother.handoff_code and mother.llm_calls == 1
    assert mother.body == prompts.MOTHER_ESCALATE["refer_now"].replace("<CODE>", mother.handoff_code)
    assert mother.danger_signs[0]["id"] == "LLM-SCREEN" and mother.danger_screen["status"] == "flagged"
    midwife = engine.answer(question, "midwife", 30)
    assert midwife.action_level == "refer_now" and "Signs flagged:" in midwife.body
    assert log["other"] == 0  # escalations never call generation


def test_screen_kb_ids_follow_the_level(monkeypatch):
    fake(monkeypatch, {"level": "refer_soon", "kb_ids": ["KB-09"], "quote": "feel strange"})
    response = engine.answer("I feel strange today.", "mother")
    assert response.route == "escalate_soon" and response.kb_ids == ["KB-10"]


def test_invalid_quote_is_rejected(monkeypatch):
    fake(monkeypatch, {"level": "refer_now", "kb_ids": ["KB-09"], "quote": "I am bleeding heavily"})
    result = danger.screen("When is my next visit?")
    assert result.status == "failed" and result.reason == "quote is not in the user's text"
    response = engine.answer("When should I get the tetanus jab?", "mother")
    assert response.route == "answer"  # no symptom words: an invalid screen result changes nothing
    assert response.danger_screen["status"] == "failed"


def test_invalid_quote_with_symptom_words_falls_back_to_escalate_soon(monkeypatch):
    fake(monkeypatch, {"level": "refer_now", "kb_ids": ["KB-09"], "quote": "words that are not there"})
    response = engine.answer("I have felt weak all week.", "mother")
    assert response.route == "escalate_soon" and response.danger_signs == [danger.FAILSAFE_MATCH]


def test_clear_screen_continues_to_the_normal_pipeline(monkeypatch):
    log = fake(monkeypatch, {"level": "none", "kb_ids": [], "quote": ""})
    response = engine.answer("When should I get the tetanus jab?", "mother")
    assert response.route == "answer" and log == {"screen": 1, "other": 1}


def test_screen_prompt_holds_only_kb_09_10_11():
    system = danger.screen_system()
    kb = {e["id"]: e["text"] for e in __import__("yaml").safe_load(config.KB_PATH.read_text(encoding="utf-8"))}
    for kb_id, text in kb.items():
        assert (text in system) == (kb_id in ("KB-09", "KB-10", "KB-11")), kb_id


# Offline fail-safe


@pytest.mark.parametrize("question", ["I have felt weak all week.", "There is some pain low in my back.", "I have a strange ache in my side."])
def test_offline_symptom_questions_escalate_soon(question, monkeypatch):
    assert danger.detect(question).matches == []  # only the fail-safe can catch these
    monkeypatch.setattr(config, "OFFLINE", True)
    monkeypatch.setattr(llm, "_get_client", lambda: pytest.fail("offline mode must not create a client"))
    for mode in engine.MODES:
        response = engine.answer(question, mode)
        assert response.route == "escalate_soon", (question, mode, response.route)
        assert response.llm_calls == 0
        assert response.danger_screen is None or response.danger_screen["status"] in ("failed", None)
    assert engine.answer(question, "mother").handoff_code


def test_screen_failure_or_timeout_triggers_fail_safe(monkeypatch):
    fake(monkeypatch, TimeoutError("screen timed out"))
    response = engine.answer("I have felt weak all week.", "midwife")
    assert response.route == "escalate_soon" and response.action_level == "refer_soon"
    assert response.danger_screen["status"] == "failed" and "TimeoutError" in response.danger_screen["reason"]


def test_symptom_words_come_from_kb_vocabulary():
    for word in ["bleeding", "convulsions", "fits", "headache", "blurred", "fever", "weak", "abdominal", "pain",
                 "breathing", "movements", "fluid", "leaking", "green", "brown", "swelling", "ill"]:
        assert danger.has_symptom_words(word), word
    assert not danger.has_symptom_words("When should I get the tetanus jab?")


# Readable Mother footer


def test_mother_footer_is_grade_6_or_below():
    assert textstat.flesch_kincaid_grade(prompts.FOOTERS["mother"]) <= 6


def test_mother_footer_keeps_the_kb_09_and_kb_11_signs():
    footer = prompts.FOOTERS["mother"].lower()
    for words in ["not a diagnosis", "health worker", "nearest health facility now", "bleed", "fits",
                  "headache with blurry eyes", "belly pain", "fever with weakness", "trouble breathing",
                  "baby moves less", "fluid leaks"]:
        assert words in footer, words
    assert "—" not in footer
