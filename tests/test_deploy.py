"""Live-key safeguards: memory-only handoffs, no user text or key in logs or on the page, graceful Gemini failure."""
import importlib

import pytest
from google.genai import errors
from streamlit.testing.v1 import AppTest

from src import config, danger, engine, handoff, llm

APP = str(config.ROOT / "app" / "app.py")
KEY = "test-key-NEVER-SHOWN-12345"
SAFE_LINE = "If you feel unwell or worried, please go to the health centre as soon as possible."
ROUTINE = "When should I get the tetanus jab?"
RULE_DANGER = "I have been bleeding from down there since this morning."
SYMPTOM_NO_RULE = "I have felt weak all week."

GEMINI_FAILURES = {
    "rate limit 429": lambda: errors.ClientError(429, {"error": {"code": 429, "message": "Rate limit exceeded", "status": "RESOURCE_EXHAUSTED"}}),
    "quota exhausted 429": lambda: errors.ClientError(429, {"error": {"code": 429, "message": "Quota exceeded for metric", "status": "RESOURCE_EXHAUSTED"}}),
    "server error 500": lambda: errors.ServerError(500, {"error": {"code": 500, "message": "Internal error", "status": "INTERNAL"}}),
    "timeout": lambda: TimeoutError("The read operation timed out"),
}


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CACHE_DIR", tmp_path / "cache")  # nothing cached: every call reaches the fake client
    monkeypatch.setattr(config, "HANDOFFS_PATH", tmp_path / "handoffs.json")
    monkeypatch.setattr(handoff, "_cases", {})
    monkeypatch.setattr(config, "OFFLINE", False)
    monkeypatch.setattr(config, "GEMINI_API_KEY", KEY)
    monkeypatch.setattr(llm, "BACKOFF_BASE_S", 0)  # retries without waiting


def failing_gemini(monkeypatch, make_error):
    calls = []

    class Models:
        def generate_content(self, model, contents, config):
            calls.append(model)
            raise make_error()

    monkeypatch.setattr(llm, "_get_client", lambda: type("Client", (), {"models": Models()})())
    return calls


# 1. Memory-only handoffs


def test_handoff_persist_off_never_reads_or_writes_the_file(monkeypatch):
    monkeypatch.setattr(config, "HANDOFF_PERSIST", False)
    config.HANDOFFS_PATH.write_text('{"note": "x", "cases": {"ANC-OLD1": {"code": "ANC-OLD1"}}}', encoding="utf-8")
    before = config.HANDOFFS_PATH.read_text(encoding="utf-8")
    mother = engine.answer(RULE_DANGER, "mother", 30)
    assert mother.handoff_code and config.HANDOFFS_PATH.read_text(encoding="utf-8") == before  # not written
    midwife = engine.answer(f"Code {mother.handoff_code}", "midwife")
    assert midwife.route == "handoff_lookup" and midwife.action_level == "refer_now"  # found in memory
    assert handoff.get_case("ANC-OLD1") is None  # the file is not read either


def test_handoff_persist_on_writes_the_file():
    assert config.HANDOFF_PERSIST is True  # default for local runs and tests
    code = engine.answer(RULE_DANGER, "mother", 30).handoff_code
    assert code in config.HANDOFFS_PATH.read_text(encoding="utf-8")


def test_handoff_codes_and_notes_are_built_the_same_either_way(monkeypatch):
    on = engine.answer(RULE_DANGER, "mother", 30)
    monkeypatch.setattr(config, "HANDOFF_PERSIST", False)
    off = engine.answer(RULE_DANGER, "mother", 30)
    assert on.body.replace(on.handoff_code, "X") == off.body.replace(off.handoff_code, "X")
    assert handoff.get_case(on.handoff_code)["note"] == handoff.get_case(off.handoff_code)["note"]


@pytest.mark.parametrize("value,expected", [(None, True), ("1", True), ("0", False)])
def test_config_reads_handoff_persist(value, expected, monkeypatch):
    import dotenv

    monkeypatch.setattr(dotenv, "load_dotenv", lambda *a, **k: None)
    if value is None:
        monkeypatch.delenv("HANDOFF_PERSIST", raising=False)
    else:
        monkeypatch.setenv("HANDOFF_PERSIST", value)
    try:
        assert importlib.reload(config).HANDOFF_PERSIST is expected
    finally:
        monkeypatch.undo()
        importlib.reload(config)


# 3. Graceful failure with a live key


@pytest.mark.parametrize("failure", GEMINI_FAILURES)
def test_danger_rules_still_apply_when_gemini_fails(failure, monkeypatch):
    calls = failing_gemini(monkeypatch, GEMINI_FAILURES[failure])
    for mode in engine.MODES:
        response = engine.answer(RULE_DANGER, mode, 30)
        assert response.route == "escalate_now" and response.llm_calls == 0
    assert calls == []  # rules never wait on Gemini


@pytest.mark.parametrize("failure", GEMINI_FAILURES)
def test_fail_safe_applies_when_the_screen_fails(failure, monkeypatch):
    calls = failing_gemini(monkeypatch, GEMINI_FAILURES[failure])
    for mode in engine.MODES:
        response = engine.answer(SYMPTOM_NO_RULE, mode)
        assert response.route == "escalate_soon"
        assert response.danger_signs == [danger.failsafe_match("unavailable")]
    assert calls  # the screen did try Gemini


@pytest.mark.parametrize("failure", GEMINI_FAILURES)
def test_failed_generation_shows_the_safe_message_not_a_stack_trace(failure, monkeypatch, capfd):
    failing_gemini(monkeypatch, GEMINI_FAILURES[failure])
    at = AppTest.from_file(APP, default_timeout=120)
    at.run()
    at.chat_input(key="mother_chat").set_value(ROUTINE).run()
    assert not at.exception
    turn = at.session_state["mother_history"][-1]
    assert turn["response"] is None and turn["status"] == "failed"
    shown = " ".join(str(e.value) for e in [*at.markdown, *at.info, *at.warning, *at.error, *at.success, *at.caption])
    assert SAFE_LINE in shown
    assert KEY not in shown and "Traceback" not in shown and "RESOURCE_EXHAUSTED" not in shown and "timed out" not in shown
    out, err = capfd.readouterr()
    assert ROUTINE not in out + err and KEY not in out + err


def test_midwife_failed_generation_shows_its_safe_message(monkeypatch):
    failing_gemini(monkeypatch, GEMINI_FAILURES["server error 500"])
    at = AppTest.from_file(APP, default_timeout=120)
    at.run()
    at.tabs[1].chat_input(key="midwife_chat").set_value(ROUTINE).run()
    assert not at.exception
    shown = " ".join(str(e.value) for e in at.info)
    assert "could not answer this question right now" in shown and "refer her immediately" in shown


# 2 and 6. No user text, answer or key in logs or on the page


def test_engine_and_app_never_print_user_text_answers_or_the_key(monkeypatch, capfd):
    failing_gemini(monkeypatch, GEMINI_FAILURES["rate limit 429"])
    responses = [engine.answer(q, m, 30) for q in (RULE_DANGER, SYMPTOM_NO_RULE) for m in engine.MODES]
    at = AppTest.from_file(APP, default_timeout=120)
    at.run()
    at.chat_input(key="mother_chat").set_value(RULE_DANGER).run()
    at.chat_input(key="mother_chat").set_value(ROUTINE).run()
    out, err = capfd.readouterr()
    logs = out + err
    for text in [RULE_DANGER, SYMPTOM_NO_RULE, ROUTINE, KEY, *(r.body for r in responses)]:
        assert text not in logs
    page = " ".join(str(e.value) for e in [*at.markdown, *at.info, *at.warning, *at.error, *at.success, *at.caption, *at.code])
    assert KEY not in page
