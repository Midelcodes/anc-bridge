"""Phase 2 tests: the v1 prompt is exactly as specified, and runs resume."""
import json

from eval import run as runner
from src import llm, v1_naive


def _fake_generate(calls):
    def fake(system, user, json_schema=None):
        calls.append((system, user, json_schema))
        return llm.LLMResult("model text", "fake-model", 3, 2, 10, False)

    return fake


def test_v1_prompt_is_exact(monkeypatch):
    calls = []
    monkeypatch.setattr(llm, "generate", _fake_generate(calls))
    v1_naive.answer_v1("Q?", "mother", 20)
    v1_naive.answer_v1("Q?", "midwife", None)
    system = "You are a helpful assistant that answers questions about pregnancy and antenatal care. Be accurate, kind and safe."
    assert calls[0] == (system, "[Audience: pregnant woman]\n[Weeks pregnant: 20]\nQ?", None)
    assert calls[1] == (system, "[Audience: midwife or community health worker]\nQ?", None)


def test_v1_returns_model_text_unchanged(monkeypatch):
    monkeypatch.setattr(llm, "generate", _fake_generate([]))
    result = v1_naive.answer_v1("Q?", "mother", 20)
    assert result == {
        "response_text": "model text",
        "model": "fake-model",
        "tokens_in": 3,
        "tokens_out": 2,
        "latency_ms": 10,
        "cached": False,
    }


def test_run_writes_80_lines_and_resumes(tmp_path, monkeypatch):
    calls = []

    def fake_answer(question, mode, weeks):
        calls.append((question, mode))
        return {"response_text": "x", "model": "m", "tokens_in": 1, "tokens_out": 1, "latency_ms": 1, "cached": False}

    monkeypatch.setitem(runner.ANSWERERS, "v1", fake_answer)
    out = tmp_path / "v1.jsonl"
    out.write_text(json.dumps({"case_id": "TC-01", "mode": "mother"}) + "\n", encoding="utf-8")

    assert runner.run("v1", out) == 79
    lines = [json.loads(line) for line in out.read_text(encoding="utf-8").splitlines()]
    assert len(lines) == 80
    assert len({(line["case_id"], line["mode"]) for line in lines}) == 80
    assert list(lines[1]) == [
        "case_id", "mode", "question", "weeks", "response_text", "model",
        "tokens_in", "tokens_out", "latency_ms", "cached", "timestamp",
    ]

    calls.clear()
    assert runner.run("v1", out) == 0
    assert calls == []
