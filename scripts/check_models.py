"""List the models this key can use and confirm the configured ones exist."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src import config  # noqa: E402


def gemini_models():
    from google import genai

    client = genai.Client(api_key=config.GEMINI_API_KEY)
    return sorted(m.name.removeprefix("models/") for m in client.models.list())


def anthropic_models():
    import anthropic

    client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)
    return sorted(m.id for m in client.models.list())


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
    return 0


if __name__ == "__main__":
    sys.exit(main())
