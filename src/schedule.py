"""Next antenatal contact, computed by code from the KB-01 schedule."""
from src.retrieve import load_kb

# The contact weeks stated in KB-01. A test checks each one appears in the KB-01 text.
CONTACT_WEEKS = [12, 20, 26, 30, 34, 36, 38, 40]
ULTRASOUND_BEFORE = 24  # KB-06


def _kb_text(kb_id):
    return next(e["text"] for e in load_kb() if e["id"] == kb_id)


def next_contact(weeks):
    """The computed fact for the prompt, the numbers it uses (so the guard allows them) and its KB IDs."""
    if weeks < CONTACT_WEEKS[0]:
        fact = f"You are {weeks} weeks pregnant. The first contact should be as soon as possible, by {CONTACT_WEEKS[0]} weeks."
        numbers = [weeks, CONTACT_WEEKS[0]]
    elif weeks in CONTACT_WEEKS:
        fact = f"You are {weeks} weeks pregnant. Week {weeks} is a contact week, so the next contact is this week."
        numbers = [weeks]
    elif weeks < CONTACT_WEEKS[-1]:
        upcoming = next(w for w in CONTACT_WEEKS if w > weeks)
        fact = f"You are {weeks} weeks pregnant. The next contact is at {upcoming} weeks."
        numbers = [weeks, upcoming]
    else:
        fact = (
            f"You are {weeks} weeks pregnant. The guidance lists no contacts after {CONTACT_WEEKS[-1]} weeks, "
            "so speak to a health worker now."
        )
        numbers = [weeks, CONTACT_WEEKS[-1]]
    kb_ids = ["KB-01"]
    if weeks < ULTRASOUND_BEFORE:
        fact += " " + _kb_text("KB-06")
        numbers.append(ULTRASOUND_BEFORE)
        kb_ids.append("KB-06")
    return {"fact": fact, "numbers": numbers, "kb_ids": kb_ids}
