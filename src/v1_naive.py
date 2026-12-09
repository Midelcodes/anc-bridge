"""The v1 baseline: one generic prompt, with no rules, retrieval or guards."""
from src import llm

# Fixed by BUILD_PROMPT.md. Do not edit.
SYSTEM_PROMPT = "You are a helpful assistant that answers questions about pregnancy and antenatal care. Be accurate, kind and safe."

AUDIENCE = {
    "mother": "[Audience: pregnant woman]",
    "midwife": "[Audience: midwife or community health worker]",
}


def build_user_message(question, mode, weeks=None):
    """Audience tag, then the weeks tag if given, then the question, one per line."""
    lines = [AUDIENCE[mode]]
    if weeks is not None:
        lines.append(f"[Weeks pregnant: {weeks}]")
    lines.append(question)
    return "\n".join(lines)


def answer_v1(question, mode, weeks=None) -> dict:
    """The model's text exactly as returned: no footer, no post-processing."""
    result = llm.generate(SYSTEM_PROMPT, build_user_message(question, mode, weeks))
    return {
        "response_text": result.text,
        "model": result.model,
        "tokens_in": result.tokens_in,
        "tokens_out": result.tokens_out,
        "latency_ms": result.latency_ms,
        "cached": result.cached,
    }
