"""List the models this key can use and confirm the configured ones exist."""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src import cache, config  # noqa: E402

JUDGE_PING_SYSTEM = "Reply with one word."
JUDGE_PING_USER = "Say ok."
JUDGE_PING_MAX_TOKENS = 1024


def gemini_models():
    from google import genai

    client = genai.Client(api_key=config.GEMINI_API_KEY)
    return sorted(m.name.removeprefix("models/") for m in client.models.list())


def anthropic_models():
    import anthropic

    client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)
    return sorted(m.id for m in client.models.list())


def ping_anthropic_judge():
    """One tiny call to the Anthropic judge, cached so reruns cost nothing. Returns (record, cached).

    No temperature is sent: claude-haiku-5-5 rejects non-default sampling values.
    Judge results are made repeatable by the disk cache instead.
    """
    model = config.ANTHROPIC_JUDGE_MODEL
    key = cache.make_key(model, JUDGE_PING_SYSTEM, JUDGE_PING_USER, None, None)
    record = cache.get(key)
    if record is not None:
        return record, True
    if config.OFFLINE:
        raise RuntimeError("OFFLINE=1 and the judge test call is not cached.")

    import anthropic

    client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)
    start = time.perf_counter()
    response = client.messages.create(
        model=model,
        max_tokens=JUDGE_PING_MAX_TOKENS,
        system=JUDGE_PING_SYSTEM,
        messages=[{"role": "user", "content": JUDGE_PING_USER}],
    )
    latency_ms = round((time.perf_counter() - start) * 1000)
    text = "".join(block.text for block in response.content if block.type == "text")
    request = {
        "model": model,
        "system": JUDGE_PING_SYSTEM,
        "user": JUDGE_PING_USER,
        "temperature": None,
        "seed": None,
        "max_tokens": JUDGE_PING_MAX_TOKENS,
        "answered_by": response.model,
        "stop_reason": response.stop_reason,
    }
    record = cache.put(key, request, text, response.usage.input_tokens, response.usage.output_tokens, latency_ms)
    return record, False


def main():
    if not config.GEMINI_API_KEY:
        print("GEMINI_API_KEY is not set. Add it to .env and run again.")
        return 2

    available = gemini_models()
    print(f"Gemini models available to this key ({len(available)}):")
    for name in available:
        print(f"  {name}")

    required = [("GEMINI_MODEL", config.GEMINI_MODEL), ("GEMINI_FALLBACK_MODEL", config.GEMINI_FALLBACK_MODEL)]
    if config.ANTHROPIC_API_KEY:
        judge_available = anthropic_models()
        judge = ("judge (Anthropic)", config.ANTHROPIC_JUDGE_MODEL)
    else:
        judge_available = available
        judge = ("JUDGE_MODEL", config.JUDGE_MODEL)

    print("\nConfigured models:")
    missing = []
    for label, name in required:
        ok = name in available
        print(f"  {'OK     ' if ok else 'MISSING'}  {label} = {name}")
        if not ok:
            missing.append(name)
    ok = judge[1] in judge_available
    print(f"  {'OK     ' if ok else 'MISSING'}  {judge[0]} = {judge[1]}")
    if not ok:
        missing.append(judge[1])

    if missing:
        print(f"\nMissing: {', '.join(missing)}. Stop and tell Joshua.")
        return 1
    print("\nAll configured models exist.")

    if config.ANTHROPIC_API_KEY:
        import anthropic

        try:
            record, cached = ping_anthropic_judge()
        except (anthropic.APIStatusError, anthropic.APIConnectionError) as error:
            print(f"\nJudge test call FAILED: {type(error).__name__}: {error}")
            return 1
        request = record["request"]
        print(
            f"\nJudge test call: model={request['answered_by']} stop_reason={request['stop_reason']} "
            f"text={record['response_text']!r} tokens_in={record['tokens_in']} tokens_out={record['tokens_out']} "
            f"latency_ms={record['latency_ms']} cached={cached}"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
