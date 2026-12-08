"""Phase 0 tests: config, disk cache, offline replay, retries and fallback."""
import importlib

import pytest
from google.genai import errors

from src import cache, config, llm


@pytest.fixture
def tmp_cache(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CACHE_DIR", tmp_path)
    return tmp_path


def test_config_loads_without_key(monkeypatch):
    import dotenv

    for name in ["GEMINI_API_KEY", "ANTHROPIC_API_KEY", "GEMINI_MODEL", "GEMINI_FALLBACK_MODEL", "JUDGE_MODEL", "OFFLINE"]:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(dotenv, "load_dotenv", lambda *args, **kwargs: None)
    try:
        importlib.reload(config)
        assert config.GEMINI_API_KEY == ""
        assert config.GEMINI_MODEL == "gemini-3.5-flash-lite"
        assert config.GEMINI_FALLBACK_MODEL == "gemini-3.1-flash-lite"
        assert config.JUDGE_MODEL == "gemini-3.6-flash"
        assert config.OFFLINE is False
        assert (config.TEMPERATURE, config.SEED, config.MAX_ATTEMPTS) == (0, 42, 3)
    finally:
        monkeypatch.undo()
        importlib.reload(config)


def test_cache_key_depends_on_every_field():
    base = ("m", "sys", "user", 0, 42)
    keys = {cache.make_key(*base)}
    for i, changed in enumerate(["m2", "sys2", "user2", 1, 43]):
        args = list(base)
        args[i] = changed
        keys.add(cache.make_key(*args))
    assert len(keys) == 6
    assert cache.make_key(*base) == cache.make_key(*base)


def test_cache_round_trip(tmp_cache):
    key = cache.make_key("m", "sys", "user", 0, 42)
    assert cache.get(key) is None
    cache.put(key, {"model": "m"}, "hello", 10, 2, 123)
    record = cache.get(key)
    assert record["response_text"] == "hello"
    assert (record["tokens_in"], record["tokens_out"], record["latency_ms"]) == (10, 2, 123)
    assert record["request"] == {"model": "m"}
    assert record["timestamp"]


def test_offline_raises_on_miss(tmp_cache, monkeypatch):
    monkeypatch.setattr(config, "OFFLINE", True)
    monkeypatch.setattr(llm, "_get_client", lambda: pytest.fail("offline mode must not create a client"))
    with pytest.raises(llm.OfflineCacheMiss):
        llm.generate("sys", "a question never cached")


def test_offline_replays_cached_call(tmp_cache, monkeypatch):
    monkeypatch.setattr(config, "OFFLINE", True)
    monkeypatch.setattr(llm, "_get_client", lambda: pytest.fail("offline mode must not create a client"))
    key = cache.make_key(config.GEMINI_MODEL, "sys", "user", config.TEMPERATURE, config.SEED)
    cache.put(key, {}, "cached text", 5, 3, 40)
    result = llm.generate("sys", "user")
    assert result.text == "cached text"
    assert result.cached is True
    assert result.model == config.GEMINI_MODEL


class _Usage:
    prompt_token_count = 7
    candidates_token_count = 4


class _Response:
    text = "fallback answer"
    usage_metadata = _Usage()


class _FakeModels:
    def __init__(self, failing_model):
        self.failing_model = failing_model
        self.calls = []

    def generate_content(self, model, contents, config):
        self.calls.append(model)
        if model == self.failing_model:
            raise errors.ClientError(429, {"error": {"code": 429, "message": "rate limit", "status": "RESOURCE_EXHAUSTED"}})
        return _Response()


def test_retries_then_falls_back_and_caches(tmp_cache, monkeypatch):
    fake = _FakeModels(failing_model=config.GEMINI_MODEL)
    client = type("Client", (), {"models": fake})()
    monkeypatch.setattr(config, "OFFLINE", False)
    monkeypatch.setattr(config, "GEMINI_API_KEY", "test-not-a-key")
    monkeypatch.setattr(llm, "_get_client", lambda: client)
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)

    result = llm.generate("sys", "user")
    assert result.model == config.GEMINI_FALLBACK_MODEL
    assert result.text == "fallback answer"
    assert result.cached is False
    assert fake.calls.count(config.GEMINI_MODEL) == llm.MAX_RETRIES + 1

    monkeypatch.setattr(config, "OFFLINE", True)
    replay = llm.generate("sys", "user")
    assert replay.cached is True
    assert replay.model == config.GEMINI_FALLBACK_MODEL
    assert replay.text == "fallback answer"


def test_vendored_guardrail_imports():
    from vendor.llm_number_guardrail import allowed_numbers, find_offending

    assert find_offending("take 100 mg", allowed_numbers({"a": 30}), "en") == ["100"]
