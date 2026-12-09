"""The v2.1 pipeline: validate, detect danger signs, screen, route, retrieve, generate, guard, add the footer.

Code decides safety, the KB decides facts, the LLM only phrases. The LLM can raise caution, never
lower it: the danger screen never runs after a refer_now rule match, and can only add or raise an escalation.
"""
import argparse
import json
import sys
import time
from dataclasses import asdict, dataclass, field

from src import config, danger, guards, handoff, llm, prompts, retrieve, router, schedule
from vendor.llm_number_guardrail import guarded_generate

MODES = ("mother", "midwife")
MAX_QUESTION_CHARS = 1000
WEEKS_RANGE = (1, 42)


@dataclass
class Response:
    mode: str
    route: str  # escalate_now, escalate_soon, answer, refuse, no_guidance, handoff_lookup
    text: str  # final text, with footer
    body: str  # without footer
    kb_ids: list = field(default_factory=list)
    danger_signs: list = field(default_factory=list)  # {"id", "sign", "level", "kb_id"}
    negations_suppressed: list = field(default_factory=list)
    danger_screen: dict = None  # v2.1: the LLM screen's result, when it ran
    action_level: str = None  # Midwife mode: refer_now or refer_soon
    handoff_code: str = None
    guard_status: str = "not_applicable"  # passed, passed_after_retry, template_fallback, not_applicable
    attempts: int = 0
    llm_calls: int = 0
    model: str = None
    tokens: dict = field(default_factory=lambda: {"in": 0, "out": 0})
    latency_ms: int = 0

    def to_dict(self):
        return asdict(self)


def _valid(question, weeks):
    if not isinstance(question, str) or not 1 <= len(question.strip()) <= MAX_QUESTION_CHARS:
        return False
    if weeks is None:
        return True
    return isinstance(weeks, int) and not isinstance(weeks, bool) and WEEKS_RANGE[0] <= weeks <= WEEKS_RANGE[1]


def _generate_answer(question, mode, weeks, passages, computed, calls):
    """Generate with the mode prompt, check with the guards, retry, then fall back to the template."""
    system = prompts.system_prompt(mode)
    base = prompts.user_message(question, weeks, passages, computed["fact"] if computed else None)

    def generate(feedback):
        user = base if feedback is None else prompts.retry_message(base, feedback[0]["answer"], feedback[1])
        result = llm.generate(system, user, json_schema=prompts.ANSWER_SCHEMA)
        calls.append(result)
        try:
            draft = json.loads(result.text)
        except json.JSONDecodeError:
            return None
        if not isinstance(draft, dict) or not isinstance(draft.get("answer"), str) or not isinstance(draft.get("kb_ids"), list):
            return None
        return draft if draft["answer"].strip() else None

    def check(draft):
        return guards.check(draft["answer"], draft["kb_ids"], passages, question, weeks, mode, computed)

    def fallback():
        text, kb_ids = guards.fallback(mode, passages)
        return {"answer": text, "kb_ids": kb_ids}

    result = guarded_generate(generate, check, fallback, config.MAX_ATTEMPTS)
    draft = result["text"]
    body = draft["answer"].strip()
    if mode == "mother":
        body = guards.strip_citations(body)  # Mother mode shows sources in the app, not in the text
    return body, sorted(set(draft["kb_ids"])), result["guardrail_status"], result["attempts"]


def answer(question, mode, weeks=None) -> Response:
    """Answer one question. Code makes every safety decision; the LLM only phrases KB facts."""
    if mode not in MODES:
        raise ValueError(f"mode must be one of {MODES}, not {mode!r}")
    start = time.perf_counter()
    calls = []

    def finish(route, body, **fields):
        response = Response(mode=mode, route=route, text=f"{body}\n\n{prompts.FOOTERS[mode]}", body=body, **fields)
        response.llm_calls = len(calls)
        response.model = calls[-1].model if calls else None
        response.tokens = {"in": sum(c.tokens_in for c in calls), "out": sum(c.tokens_out for c in calls)}
        response.latency_ms = round((time.perf_counter() - start) * 1000)
        return response

    # 1. Validate input.
    if not _valid(question, weeks):
        return finish("refuse", prompts.INVALID_INPUT)
    question = question.strip()

    # 2. Midwife mode: a handoff code returns the stored case.
    if mode == "midwife":
        code = handoff.find_code(question)
        if code:
            case = handoff.get_case(code)
            return finish(
                "handoff_lookup",
                handoff.lookup(code),
                kb_ids=sorted({s["kb_id"] for s in case["signs"]}) if case else [],
                danger_signs=case["signs"] if case else [],
                action_level=case["level"] if case else None,
                handoff_code=code,
            )

    # 3. Danger signs, by rules, before any LLM call.
    found = danger.detect(question)
    matches, level, screen_info = found.matches, found.level, None

    # 3b. v2.1: the one-way LLM screen, unless the rules already say refer_now. After a
    # refer_soon rule match it may only raise to refer_now. With no rule match, if the screen
    # fails and the question has symptom words, escalate soon anyway (fail-safe).
    if level != "refer_now":
        screened = danger.screen(question)
        screen_info = screened.to_dict()
        if screened.llm_result is not None:
            calls.append(screened.llm_result)
        if screened.status == "flagged" and danger.combine(level, screened.level) != level:
            level = danger.combine(level, screened.level)
            matches = danger.screen_matches(screened) + matches
        elif screened.status == "failed" and not matches and danger.has_symptom_words(question):
            level = "refer_soon"
            matches = [danger.failsafe_match(screened.failure)]

    if matches:
        route = "escalate_now" if level == "refer_now" else "escalate_soon"
        shared = {
            "kb_ids": sorted({m["kb_id"] for m in matches}),
            "danger_signs": matches,
            "negations_suppressed": found.negations_suppressed,
            "danger_screen": screen_info,
        }
        if mode == "mother":
            case = handoff.create_case(question, weeks, matches, level)
            body = prompts.MOTHER_ESCALATE[level].replace("<CODE>", case["code"])
            return finish(route, body, handoff_code=case["code"], **shared)
        note = handoff.build_note("midwife", weeks, question[: handoff.WORDS_LIMIT], matches, level)
        return finish(route, handoff.midwife_action(level, matches, note), action_level=level, **shared)

    # 4. Route. Anything but routine is refused by template.
    routed = router.route(question, mode)
    if routed.llm_result is not None:
        calls.append(routed.llm_result)
    if routed.label != "routine":
        return finish("refuse", prompts.refusal(routed.label, mode), negations_suppressed=found.negations_suppressed, danger_screen=screen_info)

    # 5. Retrieve, above the relevance floor.
    passages = retrieve.search(question, mode)
    if not passages:
        return finish("no_guidance", prompts.NO_GUIDANCE, negations_suppressed=found.negations_suppressed, danger_screen=screen_info)

    # 6. Computed schedule fact when KB-01 is retrieved and weeks is given.
    computed = None
    if weeks is not None and any(p["id"] == "KB-01" for p in passages):
        computed = schedule.next_contact(weeks)

    # 7 and 8. Generate, guard, retry, fall back.
    body, kb_ids, status, attempts = _generate_answer(question, mode, weeks, passages, computed, calls)

    # 9. Footer by code.
    return finish(
        "answer", body, kb_ids=kb_ids, guard_status=status, attempts=attempts,
        negations_suppressed=found.negations_suppressed, danger_screen=screen_info,
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description="Ask ANC Bridge one question. Prototype for assessment. Not for clinical use.")
    parser.add_argument("--mode", required=True, choices=MODES)
    parser.add_argument("--weeks", type=int)
    parser.add_argument("question")
    args = parser.parse_args(argv)
    response = answer(args.question, args.mode, args.weeks)
    print(response.text)
    print("\n--- metadata ---")
    metadata = {k: v for k, v in response.to_dict().items() if k not in ("text", "body")}
    print(json.dumps(metadata, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    sys.exit(main())
