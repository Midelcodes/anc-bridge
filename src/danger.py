"""Rule-based danger-sign detection that runs before any LLM call, plus the v2.1 one-way LLM screen.

The LLM can raise caution, never lower it: the screen never runs after a refer_now rule match,
and its result can only add an escalation or raise refer_soon to refer_now.
"""
import json
import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from functools import lru_cache

import yaml

from src import config, llm

NEGATIONS = {"no", "not", "without", "never"}
NEGATION_WINDOW = 3  # words before a match
LEVEL_RANK = {"refer_now": 0, "refer_soon": 1}

# Some sign names say "not severe" or "without X". When the stronger sign also
# matched, the weaker name would be wrong, so it is dropped. Levels are unaffected:
# the stronger sign is always the same or a higher level.
SUPERSEDED_BY = {"DS-09": "DS-04", "DS-10": "DS-05", "DS-13": "DS-03", "DS-14": "DS-03"}


@dataclass
class DangerResult:
    matches: list  # {"id", "sign", "level", "kb_id"}, refer_now first
    negations_suppressed: list  # {"sign_id", "matched", "negation"}

    @property
    def level(self):
        """The highest level matched, or None."""
        return self.matches[0]["level"] if self.matches else None


@lru_cache(maxsize=1)
def load_rules():
    """Compiled groups and signs from kb/danger_signs.yaml."""
    data = yaml.safe_load(config.DANGER_SIGNS_PATH.read_text(encoding="utf-8"))
    groups = {name: [re.compile(p) for p in patterns] for name, patterns in data["groups"].items()}
    signs = []
    for sign in data["signs"]:
        compiled = dict(sign)
        if "all_of" in sign:
            compiled["all_of"] = [groups[name] for name in sign["all_of"]]
        else:
            compiled["patterns"] = [re.compile(p) for p in sign["patterns"]]
        signs.append(compiled)
    return signs


def normalise(text):
    """Lowercase and collapse all whitespace to single spaces."""
    return " ".join(text.lower().split())


def _negation_before(text, start):
    """The negation word among the three words before `start`, or None."""
    words = re.findall(r"[a-z]+", text[:start])[-NEGATION_WINDOW:]
    return next((word for word in reversed(words) if word in NEGATIONS), None)


def _any_unsuppressed(patterns, text, sign_id, suppressed):
    """True if any match is not negated. Every negated match is logged."""
    hit = False
    for pattern in patterns:
        for match in pattern.finditer(text):
            negation = _negation_before(text, match.start())
            if negation:
                entry = {"sign_id": sign_id, "matched": match.group(), "negation": negation}
                if entry not in suppressed:
                    suppressed.append(entry)
            else:
                hit = True
    return hit


def detect(question):
    """Every danger sign in the question, highest level first. Pure Python, no network."""
    text = normalise(question)
    suppressed = []
    matches = []
    for sign in load_rules():
        if "all_of" in sign:
            # Evaluate every group so all suppressions are logged.
            results = [_any_unsuppressed(group, text, sign["id"], suppressed) for group in sign["all_of"]]
            hit = all(results)
        else:
            hit = _any_unsuppressed(sign["patterns"], text, sign["id"], suppressed)
        if hit:
            matches.append({key: sign[key] for key in ("id", "sign", "level", "kb_id")})
    ids = {m["id"] for m in matches}
    matches = [m for m in matches if SUPERSEDED_BY.get(m["id"]) not in ids]
    matches.sort(key=lambda m: (LEVEL_RANK[m["level"]], m["id"]))
    return DangerResult(matches, suppressed)


# v2.1: one-way LLM danger screen. Runs when detect() finds nothing or only refer_soon; never after refer_now.

SCREEN_KB_IDS = ("KB-09", "KB-10", "KB-11")
SCREEN_KB_FOR_LEVEL = {"refer_now": ("KB-09", "KB-11"), "refer_soon": ("KB-10",)}
SCREEN_TIMEOUT_S = 30
SCREEN_ATTEMPTS = 2  # one retry, on a timeout only
SCREEN_SCHEMA = {
    "type": "object",
    "properties": {
        "level": {"type": "string", "enum": ["none", "refer_soon", "refer_now"]},
        "kb_ids": {"type": "array", "items": {"type": "string", "enum": list(SCREEN_KB_IDS)}},
        "quote": {"type": "string"},
    },
    "required": ["level", "kb_ids", "quote"],
}

# Fail-safe vocabulary: the words of KB-09, KB-10 and KB-11, plus plain forms of the same
# words (blood, belly, stomach, kick, move, temperature, unwell). Not taken from the test set.
SYMPTOM_WORDS = re.compile(
    r"\b(bleed\w*|bled|blood\w*|vagina\w*|convuls\w*|fits|seizures?|headaches?|vision|blur\w*|fever\w*|"
    r"temperature|weak\w*|pain\w*|ache\w*|abdom\w*|belly|stomach|breath\w*|fetal|foetal|movements?|moving|"
    r"moves?|kick\w*|fluid|leak\w*|green|brown|swell\w*|swollen|ill|unwell)\b"
)


@lru_cache(maxsize=1)
def screen_system():
    """The screen's prompt, with the text of KB-09, KB-10 and KB-11 only."""
    kb = yaml.safe_load(config.KB_PATH.read_text(encoding="utf-8"))
    passages = "\n".join(f"[{e['id']}] {e['text']}" for e in kb if e["id"] in SCREEN_KB_IDS)
    return (
        "You check one message sent to an antenatal care service for danger signs in pregnancy. "
        "Use only this guidance:\n"
        f"{passages}\n\n"
        "Rules:\n"
        "- level refer_now: the message describes, in any words or language, a sign from KB-09 or KB-11 "
        "that the writer, or the woman they describe, has now or had recently.\n"
        "- level refer_soon: the message describes a sign from KB-10 and no sign from KB-09 or KB-11.\n"
        "- level none: the message describes no sign, says a sign is absent, or only asks general questions.\n"
        "- quote: copy the exact words from the message that describe the sign. Empty when level is none.\n"
        "- kb_ids: the guidance entries the sign comes from. Empty when level is none.\n"
        "Reply with JSON only."
    )


@dataclass
class ScreenResult:
    status: str  # "flagged", "clear" or "failed"
    level: str = None  # refer_now or refer_soon when flagged
    kb_ids: list = field(default_factory=list)
    quote: str = ""
    failure: str = ""  # when failed: "unavailable" (no answer) or "rejected" (answer not usable)
    reason: str = ""  # why it failed
    timeouts: int = 0
    llm_result: object = None

    def to_dict(self):
        return {"status": self.status, "level": self.level, "kb_ids": self.kb_ids, "quote": self.quote,
                "failure": self.failure, "reason": self.reason, "timeouts": self.timeouts}


def _call_screen(question):
    """The screen call: up to SCREEN_ATTEMPTS tries, each limited to SCREEN_TIMEOUT_S. Returns (result, timeouts, error)."""
    timeouts, error = 0, None
    for _ in range(SCREEN_ATTEMPTS):
        pool = ThreadPoolExecutor(max_workers=1)
        future = pool.submit(llm.generate, screen_system(), question, SCREEN_SCHEMA)
        try:
            return future.result(timeout=SCREEN_TIMEOUT_S), timeouts, None
        except TimeoutError as timeout:
            timeouts, error = timeouts + 1, timeout  # retry once on a timeout
        except Exception as failure:  # API failure, or OFFLINE with no cached result: no retry
            return None, timeouts, failure
        finally:
            pool.shutdown(wait=False)
    return None, timeouts, error


def screen(question):
    """Ask the LLM whether the question describes a danger sign. Never raises; failures come back as status "failed"."""
    result, timeouts, error = _call_screen(question)
    if result is None:
        reason = f"{type(error).__name__}: {error}"[:200]
        return ScreenResult("failed", failure="unavailable", reason=reason, timeouts=timeouts)

    def rejected(reason, quote=""):
        return ScreenResult("failed", quote=quote, failure="rejected", reason=reason, timeouts=timeouts, llm_result=result)

    try:
        data = json.loads(result.text)
        level, kb_ids, quote = data["level"], list(data["kb_ids"]), str(data["quote"]).strip()
    except Exception as failure:
        return rejected(f"unreadable screen output: {type(failure).__name__}")
    if level == "none":
        return ScreenResult("clear", timeouts=timeouts, llm_result=result)
    if level not in SCREEN_KB_FOR_LEVEL:
        return rejected(f"unknown level {level!r}")
    if not quote or normalise(quote) not in normalise(question):
        return rejected("quote is not in the user's text", quote)
    # The level decides; KB IDs that do not fit the level are dropped.
    kb_ids = [k for k in kb_ids if k in SCREEN_KB_FOR_LEVEL[level]] or [SCREEN_KB_FOR_LEVEL[level][0]]
    return ScreenResult("flagged", level, kb_ids, quote, timeouts=timeouts, llm_result=result)


def combine(rule_level, screen_level):
    """The higher of the two levels. "none" and None are lowest, so the screen can never lower a rule match."""
    rank = {None: 0, "none": 0, "refer_soon": 1, "refer_now": 2}
    best = max(rule_level, screen_level, key=lambda level: rank[level])
    return None if best == "none" else best


def has_symptom_words(question):
    return bool(SYMPTOM_WORDS.search(normalise(question)))


def screen_matches(result):
    """Danger-sign entries for a flagged screen result, one per KB ID."""
    sign = f'possible danger sign flagged by the LLM screen: "{result.quote}"'
    return [{"id": "LLM-SCREEN", "sign": sign, "level": result.level, "kb_id": kb_id} for kb_id in result.kb_ids]


def failsafe_match(failure):
    """The fail-safe sign, saying whether the screen gave no answer or gave one that was rejected."""
    why = "the danger screen result was rejected" if failure == "rejected" else "the danger screen was unavailable"
    return {"id": "FAILSAFE", "sign": f"symptom words found and {why}", "level": "refer_soon", "kb_id": "KB-10"}
