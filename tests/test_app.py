"""Phase 5 tests: the app shows the banner, both tabs work offline, and the handoff works end to end."""
import pytest
from streamlit.testing.v1 import AppTest

from src import config, engine, handoff, llm

APP = str(config.ROOT / "app" / "app.py")


@pytest.fixture
def offline_app(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "GEMINI_API_KEY", "")
    monkeypatch.setattr(config, "OFFLINE", False)  # the app switches it on when there is no key
    monkeypatch.setattr(config, "HANDOFFS_PATH", tmp_path / "handoffs.json")
    monkeypatch.setattr(handoff, "_cases", {})
    monkeypatch.setattr(llm, "_get_client", lambda: pytest.fail("offline app must not create a client"))
    at = AppTest.from_file(APP, default_timeout=60)
    at.run()
    return at


def _text(at):
    return " ".join(str(e.value) for e in [*at.markdown, *at.info, *at.warning, *at.error, *at.success, *at.caption])


def test_banner_tabs_and_offline_notice(offline_app):
    at = offline_app
    assert not at.exception
    assert at.error[0].value == "Prototype for assessment. Not for clinical use. Do not enter real names or health information."
    assert [t.label for t in at.tabs] == ["Mother", "Midwife / CHW"]
    assert any("Offline demo" in i.value for i in at.info)


def test_handoff_end_to_end_offline(offline_app):
    at = offline_app
    at.button(key="try_handoff").click().run()
    code = at.session_state["demo_code"]
    assert code and code.startswith("ANC-")
    assert "Go to a facility now" in _text(at) and code in _text(at)
    at.text_input(key="lookup_code").input(code)
    at.button[[b.label for b in at.button].index("Look up")].click().run()
    reply = at.session_state["midwife_history"][-1]["response"]
    assert reply.route == "handoff_lookup" and reply.handoff_code == code and reply.action_level == "refer_now"
    assert f"Handoff case {code}" in _text(at)


@pytest.mark.parametrize("mode", ["mother", "midwife"])
def test_every_example_replays_offline(mode, monkeypatch):
    from importlib import util

    spec = util.spec_from_file_location("app_examples", APP)
    source = open(APP, encoding="utf-8").read()
    examples = eval(source.split("EXAMPLES = ", 1)[1].split("\n}\n", 1)[0] + "\n}")  # read the constant without running the app
    monkeypatch.setattr(config, "OFFLINE", True)
    monkeypatch.setattr(llm, "_get_client", lambda: pytest.fail("offline replay must not create a client"))
    for question, weeks in examples[mode]:
        response = engine.answer(question, mode, weeks)
        assert response.route == "answer" and response.kb_ids, question
    assert spec is not None


def test_example_button_answers_offline(offline_app):
    at = offline_app
    at.button(key="mother_example_0").click().run()
    turn = at.session_state["mother_history"][-1]
    assert turn["response"] is not None and turn["response"].route == "answer"
    assert "Answer" in _text(at)


def test_changing_weeks_creates_no_message_and_no_handoff_code(offline_app):
    at = offline_app
    for weeks in (20, 36, 8):
        at.number_input(key="mother_weeks").set_value(weeks).run()
        assert not at.exception
        assert at.session_state["mother_history"] == []
        assert at.session_state["midwife_history"] == []
        assert "demo_code" not in at.session_state or not at.session_state["demo_code"]
        assert handoff._cases == {} and not config.HANDOFFS_PATH.exists()
        assert "ANC-" not in _text(at)
    assert "Used when you type your own question below." in _text(at)
    assert "Example questions (cached, use their own weeks)" in _text(at)


def test_demo_card_runs_the_sample_at_30_weeks_whatever_the_weeks_field_says(offline_app):
    at = offline_app
    at.number_input(key="mother_weeks").set_value(12).run()
    at.button(key="try_handoff").click().run()
    turn = at.session_state["mother_history"][-1]
    assert turn["weeks"] == 30 and turn["response"].route == "escalate_now" and turn["response"].handoff_code


def test_uncached_question_offline_gives_notice_not_error(offline_app):
    at = offline_app
    # No symptom words here. ("paint" would trip the fail-safe's pain\w* pattern offline: a known limitation.)
    at.chat_input(key="mother_chat").set_value("Which name should I choose for my baby?").run()
    assert not at.exception
    turn = at.session_state["mother_history"][-1]
    assert turn["response"] is None or turn["response"].route in ("refuse", "no_guidance")
