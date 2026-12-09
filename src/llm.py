"""One Gemini call path for the whole project: cache first, then the API with retries and a fallback model."""
import time
from dataclasses import dataclass

from src import cache, config

MAX_RETRIES = 5  # retries on 429 and 5xx, per model, after the first attempt
BACKOFF_BASE_S = 1  # waits 1, 2, 4, 8, 16 seconds


class OfflineCacheMiss(RuntimeError):
    """OFFLINE=1 and the call is not in the cache."""


@dataclass
class LLMResult:
    text: str
    model: str
    tokens_in: int
    tokens_out: int
    latency_ms: int
    cached: bool


_client = None


def _get_client():
    global _client
    if _client is None:
        from google import genai

        _client = genai.Client(api_key=config.GEMINI_API_KEY)
    return _client


def _models():
    """Primary model first, then the fallback, without duplicates."""
    return list(dict.fromkeys([config.GEMINI_MODEL, config.GEMINI_FALLBACK_MODEL]))


def _from_record(record, model):
    return LLMResult(
        text=record["response_text"],
        model=model,
        tokens_in=record["tokens_in"],
        tokens_out=record["tokens_out"],
        latency_ms=record["latency_ms"],
        cached=True,
    )


def _is_retryable(error):
    code = getattr(error, "code", None)
    return code == 429 or (isinstance(code, int) and 500 <= code < 600)


def _call(model, system, user, json_schema):
    """One API call. Returns (text, tokens_in, tokens_out, latency_ms)."""
    from google.genai import types

    settings = {"system_instruction": system, "temperature": config.TEMPERATURE, "seed": config.SEED}
    if json_schema is not None:
        settings["response_mime_type"] = "application/json"
        settings["response_json_schema"] = json_schema
    start = time.perf_counter()
    response = _get_client().models.generate_content(
        model=model, contents=user, config=types.GenerateContentConfig(**settings)
    )
    latency_ms = round((time.perf_counter() - start) * 1000)
    usage = response.usage_metadata
    tokens_in = (usage.prompt_token_count or 0) if usage else 0
    tokens_out = (usage.candidates_token_count or 0) if usage else 0
    return response.text or "", tokens_in, tokens_out, latency_ms


def _call_with_retries(model, system, user, json_schema):
    """Retry 429 and 5xx with exponential backoff. Other errors raise at once."""
    from google.genai import errors

    for retry in range(MAX_RETRIES + 1):
        try:
            return _call(model, system, user, json_schema)
        except errors.APIError as error:
            if not _is_retryable(error) or retry == MAX_RETRIES:
                raise
            time.sleep(BACKOFF_BASE_S * 2**retry)


def generate(system, user, json_schema=None) -> LLMResult:
    """Answer one prompt. Cache hits return at once; OFFLINE=1 never calls the API."""
    models = _models()
    keys = {m: cache.make_key(m, system, user, config.TEMPERATURE, config.SEED) for m in models}
    for model in models:
        record = cache.get(keys[model])
        if record is not None:
            return _from_record(record, model)

    if config.OFFLINE:
        raise OfflineCacheMiss(
            "OFFLINE=1 and this call is not in outputs/cache. "
            "Run once with GEMINI_API_KEY set to fill the cache, or set OFFLINE=0."
        )
    if not config.GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY is not set. Add it to .env, or use OFFLINE=1 to replay the cache.")

    from google.genai import errors

    failures = []
    for model in models:
        try:
            text, tokens_in, tokens_out, latency_ms = _call_with_retries(model, system, user, json_schema)
        except errors.APIError as error:
            failures.append(f"{model}: {error}")
            continue
        if config.CACHE_WRITE:  # CACHE_WRITE=0 (live deploy): cached calls are still read, new ones never stored
            request = {
                "model": model,
                "system": system,
                "user": user,
                "temperature": config.TEMPERATURE,
                "seed": config.SEED,
                "json_schema": json_schema,
            }
            cache.put(keys[model], request, text, tokens_in, tokens_out, latency_ms)
        return LLMResult(text, model, tokens_in, tokens_out, latency_ms, cached=False)
    raise RuntimeError("Every model failed. " + " | ".join(failures))
