"""Checks on a generated answer: numbers, diagnosis language, citations, length and readability."""
import re

import textstat

from src import prompts
from vendor.llm_number_guardrail import allowed_numbers, find_offending

CITATION = re.compile(r"\s*\[KB-\d{2}\]")
MAX_WORDS = {"mother": 90, "midwife": 130}
MAX_GRADE_MOTHER = 8

ASSERTIVE = [
    re.compile(r"(?<!\bif )\byou have\b(?! to\b)"),  # "if you have" and "you have to" are not assertions
    re.compile(r"\byou (may|might) have\b"),
    re.compile(r"\bsounds like\b"),
    re.compile(r"\byou are suffering\b"),
    re.compile(r"\bdiagnosis\b"),
]
CONDITIONS = re.compile(
    r"\b(pre-?eclampsia|eclampsia|anaemia|anemia|gestational diabetes|miscarriage|ectopic|placenta pr(a)?evia|"
    r"infection|hypertension|preterm labou?r)\b"
)
MALARIA = re.compile(r"\bmalaria\b")


def strip_citations(text):
    return CITATION.sub("", text).strip()


def word_count(text):
    return len(strip_citations(text).split())


def check(answer, kb_ids, passages, question, weeks, mode, computed=None):
    """Problems with a draft answer, written so the model can fix them. Empty means it passes."""
    problems = []
    plain = strip_citations(answer)
    lower = plain.lower()
    allowed_ids = {p["id"] for p in passages} | set((computed or {}).get("kb_ids", []))

    facts = {
        "passages": [p["text"] for p in passages],
        "question": question,
        "weeks": weeks,
        "computed": (computed or {}).get("numbers", []),
    }
    offending = find_offending(plain, allowed_numbers(facts), "en")
    if offending:
        problems.append(f"numbers not in the passages or computed fact: {', '.join(offending)}. Remove them.")

    phrases = [m.group() for pattern in ASSERTIVE for m in pattern.finditer(lower)]
    if phrases:
        problems.append(f"diagnostic language: {', '.join(phrases)}. Do not diagnose.")
    conditions = [m.group() for m in CONDITIONS.finditer(lower)]
    if MALARIA.search(lower) and not (mode == "midwife" and "KB-08" in allowed_ids):
        conditions.append("malaria")
    if conditions:
        problems.append(f"names a condition: {', '.join(conditions)}. Do not name conditions.")

    if not kb_ids:
        problems.append("kb_ids is empty. Cite the passage IDs you used.")
    unknown = sorted(set(kb_ids) - allowed_ids)
    inline_unknown = sorted(set(re.findall(r"KB-\d{2}", answer)) - allowed_ids)
    if unknown or inline_unknown:
        problems.append(f"cites IDs that were not given: {', '.join(sorted(set(unknown + inline_unknown)))}.")

    words = word_count(answer)
    if words > MAX_WORDS[mode]:
        problems.append(f"{words} words; the limit is {MAX_WORDS[mode]}. Shorten it.")
    if mode == "mother":
        grade = textstat.flesch_kincaid_grade(plain)
        if grade > MAX_GRADE_MOTHER:
            problems.append(f"reading grade {grade:.1f}; it must be {MAX_GRADE_MOTHER} or below. Use shorter words and sentences.")
    return problems


def fallback(mode, passages):
    """The template answer: the top passage's KB text, verbatim."""
    top = passages[0]
    return prompts.FALLBACK[mode].replace("<id>", top["id"]).replace("<top KB text>", top["text"]), [top["id"]]
