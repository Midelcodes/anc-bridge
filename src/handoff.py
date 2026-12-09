"""Handoff codes and referral cases passed from Mother mode to Midwife mode."""
import json
import re
import secrets
from datetime import datetime, timezone

from src import config, prompts

CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
CODE_PATTERN = re.compile(r"\bANC-[A-Z0-9]{4}\b", re.IGNORECASE)
WORDS_LIMIT = 300
NOT_FOUND = "No case found for this code."
FILE_NOTE = "SYNTHETIC demo data only. Not real patients."

_cases = {}  # in memory; mirrored to outputs/handoffs.json for the demo


def _load_file():
    path = config.HANDOFFS_PATH
    if not config.HANDOFF_PERSIST or not path.exists():  # memory only: the file is never read
        return {}
    return json.loads(path.read_text(encoding="utf-8")).get("cases", {})


def _save_file():
    if not config.HANDOFF_PERSIST:  # memory only: the file is never written
        return
    path = config.HANDOFFS_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    cases = {**_load_file(), **_cases}
    path.write_text(json.dumps({"note": FILE_NOTE, "cases": cases}, indent=2, ensure_ascii=False), encoding="utf-8", newline="\n")


def new_code():
    """ANC- plus 4 characters from an alphabet without 0, O, 1, I or L. Regenerates on collision."""
    taken = set(_cases) | set(_load_file())
    while True:
        code = "ANC-" + "".join(secrets.choice(CODE_ALPHABET) for _ in range(4))
        if code not in taken:
            return code


def find_code(text):
    """The first handoff code in the text, upper-cased, or None."""
    match = CODE_PATTERN.search(text)
    return match.group().upper() if match else None


def signs_text(matches):
    return "; ".join(f"{m['sign']} ({m['kb_id']})" for m in matches)


def build_note(source, weeks, words, matches, level):
    """Referral note in SBAR form, built by template. `source` is "mother" or "midwife"."""
    stage = f"{weeks} weeks pregnant" if weeks is not None else "Weeks of pregnancy not given"
    if source == "mother":
        situation = f'{stage}. Her words: "{words}"'
        background = "Reported through ANC Bridge Mother mode."
    else:
        situation = f'{stage}. Described by the health worker: "{words}"'
        background = "Entered in ANC Bridge Midwife mode."
    by_rules = all(m["id"].startswith("DS-") for m in matches)
    assessment = f"Signs {'matched by rules' if by_rules else 'flagged'}: {signs_text(matches)}. No diagnosis made."
    if level == "refer_now":
        kb_ids = sorted({m["kb_id"] for m in matches if m["level"] == "refer_now"})
        recommendation = f"Refer now per {' and '.join(kb_ids)}. Clinical assessment required."
    else:
        recommendation = "Refer as soon as possible per KB-10. Clinical assessment required."
    return f"Situation: {situation}. Background: {background} Assessment: {assessment} Recommendation: {recommendation}"


def midwife_action(level, matches, note):
    return prompts.MIDWIFE_REFER[level].replace("<signs>", signs_text(matches)).replace("<note>", note)


def create_case(question, weeks, matches, level):
    """Store a Mother-mode case and return it."""
    words = question[:WORDS_LIMIT]
    case = {
        "code": new_code(),
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "weeks": weeks,
        "words": words,
        "signs": matches,
        "level": level,
        "note": build_note("mother", weeks, words, matches, level),
    }
    _cases[case["code"]] = case
    _save_file()
    return case


def get_case(code):
    return _cases.get(code) or _load_file().get(code)


def lookup(code):
    """The stored case formatted for the midwife, or the not-found message."""
    case = get_case(code.upper())
    if case is None:
        return NOT_FOUND
    header = f"Handoff case {case['code']}, created {case['created_at']}."
    return f"{header} {midwife_action(case['level'], case['signs'], case['note'])}"
