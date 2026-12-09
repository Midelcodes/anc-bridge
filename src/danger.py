"""Rule-based danger-sign detection that runs before any LLM call."""
import re
from dataclasses import dataclass
from functools import lru_cache

import yaml

from src import config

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
