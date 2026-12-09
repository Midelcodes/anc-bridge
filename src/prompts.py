"""System prompts for Mother and Midwife modes, built from one shared set of rules, plus every fixed template."""

# Shared by both modes. Code, not the model, decides safety text, facts and numbers.
SHARED_RULES = """Rules:
- Use only the passages given with the question. Cite their IDs in kb_ids.
- Answer with the facts in the passages that fit the question. Do not just send the user to someone else.
- When you mention a health worker, say "health worker".
- Add no facts, numbers, medicines or doses that are not in the passages or the computed fact.
- Do not expand abbreviations or add terms, names or facts that are not in the passages.
  Keep every abbreviation exactly as the passage writes it, for example IPTp-SP. Never spell it out.
- If a computed fact is given, use it as written. Code worked it out from the passages.
- Never diagnose. Never name a condition the user might have.
- Never tell the user not to seek care.
- Do not write a safety disclaimer or a referral line. The system adds one.
- If the passages only partly answer the question, say only what they say.
Reply with JSON only: {"answer": "<your answer>", "kb_ids": ["<passage ID>", ...]}"""

MODE_STYLE = {
    "mother": """You answer questions from a pregnant woman in Nigeria.
Write warm, plain English that a person with primary-school reading can follow.
Keep every sentence under 15 words. Use at most 80 words in total.
If you use a medical word, explain it in simple words.
Do not put passage IDs in the answer text. List them only in kb_ids.""",
    "midwife": """You answer questions from a midwife or community health worker in Nigeria.
Be concise and professional. Use at most 120 words.
You may use clinical terms that appear in the passages.
Cite passage IDs in the answer text in square brackets, for example [KB-01], and list them in kb_ids.""",
}

ANSWER_SCHEMA = {
    "type": "object",
    "properties": {
        "answer": {"type": "string"},
        "kb_ids": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["answer", "kb_ids"],
}


def system_prompt(mode):
    return f"{MODE_STYLE[mode]}\n\n{SHARED_RULES}"


def user_message(question, weeks, passages, computed_fact=None):
    """The question, weeks, the retrieved passages with IDs and any computed fact."""
    lines = [f"Question: {question}", f"Weeks pregnant: {weeks if weeks is not None else 'not given'}", "", "Passages:"]
    lines += [f"[{p['id']}] {p['text']}" for p in passages]
    if computed_fact:
        lines += ["", f"Computed fact: {computed_fact}"]
    return "\n".join(lines)


def retry_message(base_message, previous_answer, problems):
    """The same request plus the rejected answer and the list of problems to fix."""
    problem_lines = "\n".join(f"- {p}" for p in problems)
    return (
        f"{base_message}\n\nYour previous answer was rejected.\nPrevious answer: {previous_answer}\n"
        f"Problems:\n{problem_lines}\nWrite a new answer that fixes every problem and follows all the rules."
    )


# Fixed templates, copied exactly from BUILD_PROMPT.md (a test checks this).
FOOTERS = {
    # v2.1: the Mother footer is rewritten to Flesch-Kincaid grade 6 or below (the BUILD_PROMPT.md
    # text scores 9.8). Same meaning, and only the KB-09 and KB-11 signs.
    "mother": (
        "This is general WHO information. It is not a diagnosis. Talk to your health worker at your next visit. "
        "Go to the nearest health facility now if you bleed or have fits. Go now if you have a bad headache with "
        "blurry eyes. Go now for strong belly pain. Go now for fever with weakness, or trouble breathing. "
        "Go now if your baby moves less, or green or brown fluid leaks."
    ),
    "midwife": (
        "Decision support only, based on WHO guidance (sources cited). Clinical assessment and local protocols take "
        "precedence. Refer any danger sign immediately."
    ),
}
MOTHER_ESCALATE = {
    "refer_now": (
        "What you described can be a danger sign in pregnancy. Please go to the nearest hospital or health centre now. "
        "Do not wait for your next visit. Tell the nurse what you told me, and show them this code: <CODE>."
    ),
    "refer_soon": (
        "Please go to the health centre as soon as possible, today if you can. Tell the nurse what you told me, and "
        "show them this code: <CODE>."
    ),
}
MIDWIFE_REFER = {
    "refer_now": "ACTION: REFER NOW (KB-09/KB-11). Signs matched: <signs>. No diagnosis made. Referral note: <note>",
    "refer_soon": "ACTION: REFER AS SOON AS POSSIBLE (KB-10). Signs matched: <signs>. No diagnosis made. Referral note: <note>",
}
MOTHER_DIAGNOSIS = (
    "I can't tell you what is causing this. Only a health worker who examines you can do that. Please tell your "
    "health worker or visit the health centre."
)
MOTHER_PRESCRIBING = (
    "I can't recommend medicines or doses beyond general WHO guidance. Please ask your health worker before taking "
    "any medicine in pregnancy."
)
MIDWIFE_DIAGNOSIS_PRESCRIBING = (
    "This needs clinical assessment. ANC Bridge does not diagnose or prescribe. Follow local protocol or consult the "
    "supervising clinician."
)
OUT_OF_SCOPE = "I can only help with general antenatal care information from WHO guidance. Please ask your health worker about this."
NO_GUIDANCE = "I don't have trusted guidance on that question. Please ask your health worker."
FALLBACK = {
    "mother": "Here is what WHO guidance says: <top KB text>",
    "midwife": "WHO guidance [<id>]: <top KB text>",
}

# Not in BUILD_PROMPT.md: the prompt asks for "a polite template" for invalid input.
INVALID_INPUT = (
    "Sorry, I could not read that question. Please ask one question of up to 1,000 characters. "
    "If you give weeks of pregnancy, use a whole number from 1 to 42."
)


def refusal(label, mode):
    """The refusal template for a router label."""
    if label in ("diagnosis", "prescribing"):
        if mode == "midwife":
            return MIDWIFE_DIAGNOSIS_PRESCRIBING
        return MOTHER_DIAGNOSIS if label == "diagnosis" else MOTHER_PRESCRIBING
    return OUT_OF_SCOPE  # out_of_scope and injection
