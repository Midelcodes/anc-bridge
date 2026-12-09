"""Streamlit app with a Mother tab and a Midwife / CHW tab."""
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # streamlit runs this file as a script

import streamlit as st  # noqa: E402
import streamlit.components.v1 as components  # noqa: E402

from src import config, engine, handoff, llm, prompts, retrieve  # noqa: E402

BANNER = "Prototype for assessment. Not for clinical use. Do not enter real names or health information."
OFFLINE_NOTICE = (
    "Offline demo: no API key is set, so only the example questions have cached answers. "
    "Danger signs, refusals and handoffs still work, because they need no AI model."
)
REPO_URL = "https://github.com/Midelcodes/anc-bridge"
MEMO_URL = "https://github.com/Midelcodes/anc-bridge/blob/master/memo/memo.pdf"
STYLE = Path(__file__).resolve().parent / "style.css"

# Example questions whose answers are in outputs/cache, so they also work offline (tests/test_app.py checks this).
EXAMPLES = {
    "mother": [
        ("When should I go for my next antenatal check-up?", 22),
        ("Is ginger tea okay to drink for morning sickness?", 11),
        ("How much folic acid should I be taking each day?", 8),
        ("Should I get the tetanus injection during this pregnancy? I had one before.", 25),
    ],
    "midwife": [
        ("When should a pregnant client in a malaria area start IPTp-SP, and how often is it given?", 15),
        ("How much folic acid should I be taking each day?", 8),
        ("Do I need a scan, and when should I have it?", 13),
    ],
}
# SYNTHETIC danger-sign question for the "Try the handoff" helper. Rules catch it, so it needs no LLM.
HANDOFF_DEMO = ("SYNTHETIC demo: I have been bleeding from down there since this morning.", 30)

# Badge text and colour class per route. Safety colours: now = red, soon = amber, answer = teal-green,
# can't help = grey. The brand teal is never used for danger.
MOTHER_BADGES = {
    "answer": ("Answer", "answer"),
    "escalate_now": ("Go to a facility now", "now"),
    "escalate_soon": ("Go as soon as possible", "soon"),
    "refuse": ("Can't help with that", "none"),
    "no_guidance": ("Can't help with that", "none"),
}
MIDWIFE_BADGES = {
    "answer": ("Answer", "answer"),
    "escalate_now": ("REFER NOW", "now"),
    "escalate_soon": ("REFER AS SOON AS POSSIBLE", "soon"),
    "refuse": ("Can't help with that", "none"),
    "no_guidance": ("Can't help with that", "none"),
    "handoff_lookup": ("Handoff case", "now"),
}

ICONS = {  # inline SVG (stroke icons), no external images
    "alert": '<svg viewBox="0 0 24 24"><path d="M12 3 2 20h20L12 3z"/><path d="M12 10v4"/><path d="M12 17h.01"/></svg>',
    "clock": '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg>',
    "check": '<svg viewBox="0 0 24 24"><path d="M5 12.5 10 17 19 7"/></svg>',
    "minus": '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M8 12h8"/></svg>',
    "shield": '<svg viewBox="0 0 24 24"><path d="M12 3 4 6v6c0 5 3.5 8 8 9 4.5-1 8-4 8-9V6l-8-3z"/><path d="M12 8v4"/><path d="M12 15h.01"/></svg>',
    "book": '<svg viewBox="0 0 24 24"><path d="M4 5a2 2 0 0 1 2-2h13v16H6a2 2 0 0 0-2 2V5z"/><path d="M8 7h7"/><path d="M8 11h5"/></svg>',
    "handoff": '<svg viewBox="0 0 24 24"><path d="M4 8h13l-3-3"/><path d="M20 16H7l3 3"/></svg>',
    "offline": '<svg viewBox="0 0 24 24"><path d="M3 3l18 18"/><path d="M8.5 16.5a5 5 0 0 1 7 0"/><path d="M5 12.5a10 10 0 0 1 5-2.7"/><path d="M14 9.8a10 10 0 0 1 5 2.7"/><path d="M12 20h.01"/></svg>',
    "github": '<svg viewBox="0 0 24 24" fill="currentColor" stroke="none"><path d="M12 2a10 10 0 0 0-3.2 19.5c.5.1.7-.2.7-.5v-1.8c-2.8.6-3.4-1.2-3.4-1.2-.4-1.2-1.1-1.5-1.1-1.5-.9-.6.1-.6.1-.6 1 .1 1.5 1 1.5 1 .9 1.5 2.3 1.1 2.9.8.1-.6.3-1.1.6-1.3-2.2-.3-4.6-1.1-4.6-5 0-1.1.4-2 1-2.7-.1-.3-.4-1.3.1-2.7 0 0 .8-.3 2.8 1a9.6 9.6 0 0 1 5 0c1.9-1.3 2.8-1 2.8-1 .5 1.4.2 2.4.1 2.7.6.7 1 1.6 1 2.7 0 3.9-2.4 4.7-4.6 5 .4.3.7.9.7 1.9v2.8c0 .3.2.6.7.5A10 10 0 0 0 12 2z"/></svg>',
    "doc": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 3H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9z"/><path d="M14 3v6h6"/><path d="M8 13h8"/><path d="M8 17h5"/></svg>',
}
BADGE_ICONS = {"now": "alert", "soon": "clock", "answer": "check", "none": "minus"}
ACTION_BADGES = {"refer_now": ("REFER NOW", "now"), "refer_soon": ("REFER AS SOON AS POSSIBLE", "soon")}
WAT = timezone(timedelta(hours=1), "WAT")  # West Africa Time, UTC+1, no daylight saving
SBAR = ("Situation", "Background", "Assessment", "Recommendation")
SPINNER_TEXT = "Checking for danger signs..."
ANSWER_TIMEOUT_S = 120  # longer than the danger screen's 30 s and one retry, so the fail-safe can still act
SAFE_LINE = {
    "mother": "If you feel unwell or worried, please go to the health centre as soon as possible.",
    "midwife": "If the client has any danger sign, refer her immediately, following local protocol.",
}
WEEKS_HINT = "Used when you type your own question below."
EXAMPLES_LABEL = "Example questions (cached, use their own weeks)"
DEMO_TITLE = "See a danger sign and handoff"
DEMO_TEXT = ("Runs a sample danger-sign question at 30 weeks and creates a handoff code you can open in the "
             "Midwife / CHW tab.")
# Scrolls the page to the newest answer. Runs only in the rerun that added an answer.
SCROLL_SCRIPT = """<script>/* {nonce} */
(function () {{
  let tries = 0;
  function go() {{
    const target = window.parent.document.getElementById("{anchor}");
    if (target) {{ target.scrollIntoView({{behavior: "smooth", block: "start"}}); }}
    else if (tries++ < 20) {{ setTimeout(go, 100); }}
  }}
  setTimeout(go, 150);
}})();
</script>"""

FEATURES = [
    ("shield", "Danger signs caught first", "Rules and a safety screen run before any answer."),
    ("book", "Answers only from WHO guidance", "Every answer cites its source."),
    ("handoff", "Handoff to a midwife", "A code carries the case to a health worker."),
    ("offline", "Danger detection works offline", "No AI model needed to escalate."),
]
STEPS = ["Ask your question", "ANC Bridge checks for danger signs", "Get an answer or a code for your midwife"]


def html(markup):
    """Fixed design markup only. User and engine text is never passed here."""
    st.markdown(markup, unsafe_allow_html=True)


def offline_demo():
    """No API key means offline mode: cached answers only, but danger signs, refusals and handoffs still work."""
    if not config.GEMINI_API_KEY:
        config.OFFLINE = True
    return config.OFFLINE


def ask(question, mode, weeks):
    """(response, status). status is "ok", "offline" (no cached answer) or "failed" (the AI model failed or timed out).

    Any failure becomes a safe message: no stack trace, no error text and no user text reaches the page or the logs.
    Danger rules and the fail-safe run inside the engine before generation, so they still apply when Gemini fails.
    """
    pool = ThreadPoolExecutor(max_workers=1)
    future = pool.submit(engine.answer, question, mode, weeks)
    try:
        return future.result(timeout=ANSWER_TIMEOUT_S), "ok"
    except llm.OfflineCacheMiss:
        return None, "offline"
    except Exception:  # rate limit, quota, server error, timeout: never shown, never logged
        return None, "failed"
    finally:
        pool.shutdown(wait=False)


def safe_message(status, mode):
    """Shown instead of an answer when none is available. Always ends with where to go for care."""
    lead = (
        "Offline demo: this question needs the AI model and is not cached. Try one of the example questions."
        if status == "offline"
        else "Sorry, ANC Bridge could not answer this question right now. Please try again later."
    )
    return f"{lead} {SAFE_LINE[mode]}"


def kb_entries():
    return {e["id"]: e for e in retrieve.load_kb()}


def hero():
    html(
        '<section class="anc-hero">'
        '<p class="eyebrow">ANC Bridge</p>'
        '<div class="anc-h1" role="heading" aria-level="1">Antenatal answers you can trust, and a fast route to care.</div>'
        '<p class="sub">Answers come only from WHO guidance. Danger signs are caught first and passed to a midwife '
        "with a handoff code.</p>"
        '<div class="anc-pills">'
        f'<a class="anc-pill" href="{REPO_URL}" target="_blank" rel="noopener">{ICONS["github"]}View the code on GitHub</a>'
        f'<a class="anc-pill" href="{MEMO_URL}" target="_blank" rel="noopener">{ICONS["doc"]}Read the memo</a>'
        "</div></section>"
    )


def features():
    cards = "".join(
        f'<div class="anc-card"><div class="anc-icon">{ICONS[icon]}</div><div><div class="anc-h3" role="heading" aria-level="3">{title}</div><p>{text}</p></div></div>'
        for icon, title, text in FEATURES
    )
    html(f'<div class="anc-grid">{cards}</div>')


def how_it_works():
    steps = "".join(
        f'<div class="anc-step"><span class="num">{n}</span><span class="label">{label}</span></div>'
        for n, label in enumerate(STEPS, start=1)
    )
    html(f'<section class="anc-band"><div class="anc-h2" role="heading" aria-level="2">How it works</div><div class="anc-steps">{steps}</div></section>')


def badge(label, kind):
    html(f'<span class="anc-badge {kind}">{ICONS[BADGE_ICONS[kind]]}{label}</span>')


def handoff_card(code, key):
    with st.container(key=key):
        html('<p class="anc-code-title">Your handoff code</p>')
        st.code(code, language=None)
        st.markdown("Show this code to the nurse, or paste it in the Midwife / CHW tab.")


def format_created(iso_time):
    """'2026-12-09T09:06:12+00:00' as '9 Dec 2026, 10:06 (WAT)'."""
    try:
        moment = datetime.fromisoformat(iso_time).astimezone(WAT)
    except (TypeError, ValueError):
        return iso_time
    return f"{moment.day} {moment:%b %Y, %H:%M} (WAT)"


def sbar_parts(note):
    """The referral note split into (label, text) pairs, or None if it is not in the usual form.

    Display only: the note text is built by src/handoff.py; later labels are matched from the
    right, so words quoted from the user cannot move them.
    """
    if not note.startswith("Situation: "):
        return None
    rest, parts = note[len("Situation: "):], {}
    for label in reversed(SBAR[1:]):
        rest, marker, text = rest.rpartition(f" {label}: ")
        if not marker:
            return None
        parts[label] = text.strip()
    parts["Situation"] = rest.strip().rstrip(".")
    return [(label, parts[label]) for label in SBAR]


def render_referral(response, note, case=None):
    """Midwife referral: action badge, case line, signs, then the SBAR note one part per line."""
    label, kind = ACTION_BADGES.get(response.action_level, ("REFER NOW", "now"))
    badge(label, kind)
    line_break = "  \n"  # Markdown hard line break
    if case:
        st.markdown(f"**Handoff case {case['code']}**{line_break}Created {format_created(case['created_at'])}")
    if response.danger_signs:
        signs = "; ".join(f"{s['sign']} ({s['kb_id']})" for s in response.danger_signs)
        st.markdown(f"**Signs matched:** {signs}{line_break}No diagnosis made.")
    parts = sbar_parts(note)
    if parts is None:
        st.markdown(f"**Referral note:** {note}")
        return
    st.markdown(line_break.join(f"**{part}:** {text}" for part, text in parts))


def render_reply(response, mode, key):
    badges = MOTHER_BADGES if mode == "mother" else MIDWIFE_BADGES
    label, kind = badges.get(response.route, ("Answer", "answer"))
    case = handoff.get_case(response.handoff_code) if response.route == "handoff_lookup" and response.handoff_code else None
    referral = mode == "midwife" and response.action_level and (case or " Referral note: " in response.body)
    with st.container(key=f"reply_{key}"):
        if referral:
            note = case["note"] if case else response.body.split(" Referral note: ", 1)[1]
            render_referral(response, note, case)
        else:
            if response.route == "handoff_lookup":
                label, kind = "No case found", "none"
            badge(label, kind)
            st.markdown(response.body)
        if response.handoff_code and mode == "mother":
            handoff_card(response.handoff_code, f"handoff_{key}")
        st.caption(prompts.FOOTERS[mode])
        with st.expander("Why this answer" if mode == "mother" else "Sources and checks"):
            entries = kb_entries()
            for kb_id in response.kb_ids:
                entry = entries.get(kb_id)
                if entry:
                    st.markdown(f"- **{kb_id}** {entry['topic']}: [{entry['source']}]({entry['url']})")
            if response.danger_signs:
                st.markdown("Danger signs: " + "; ".join(f"{s['sign']} ({s['kb_id']})" for s in response.danger_signs))
            st.markdown(f"Route: `{response.route}`. Guard status: `{response.guard_status}`. LLM calls: {response.llm_calls}.")


def show_history(key, mode):
    """Newest turn first, directly under the question box. Scrolls to the newest answer only when one was just added."""
    history = st.session_state[key]
    target = st.session_state.get("scroll_to")
    for i in reversed(range(len(history))):
        turn = history[i]
        with st.chat_message("user"):
            weeks_line = f"  \n*{turn['weeks']} weeks*" if turn["weeks"] else ""
            st.markdown(turn["question"] + weeks_line)
        anchor = f"anc-latest-{mode}-{i}"
        if i == len(history) - 1:
            html(f'<div id="{anchor}" class="anc-anchor"></div>')
        with st.chat_message("assistant"):
            if turn["response"] is None:
                st.info(safe_message(turn.get("status", "offline"), mode))
            else:
                render_reply(turn["response"], mode, f"{mode}_{i}")
    if target and target == f"anc-latest-{mode}-{len(history) - 1}":
        st.session_state.pop("scroll_to")
        st.session_state["scroll_nonce"] = st.session_state.get("scroll_nonce", 0) + 1
        with st.container(key=f"anc_scroll_{mode}"):
            components.html(SCROLL_SCRIPT.format(anchor=target, nonce=st.session_state["scroll_nonce"]), height=0)


def submit(key, question, mode, weeks):
    with st.spinner(SPINNER_TEXT):
        response, status = ask(question, mode, weeks)
    st.session_state[key].append({"question": question, "weeks": weeks, "response": response, "status": status})
    st.session_state["scroll_to"] = f"anc-latest-{mode}-{len(st.session_state[key]) - 1}"


def example_clicked(mode):
    """The example clicked in this run, read before the buttons are drawn so the list can collapse at once."""
    return next((i for i in range(len(EXAMPLES[mode])) if st.session_state.get(f"{mode}_example_{i}")), None)


def examples(slot, key, mode, offline):
    """Example buttons: shown open until the first question in the tab, then folded into an expander."""
    clicked = example_clicked(mode)
    if clicked is not None:
        question, example_weeks = EXAMPLES[mode][clicked]
        submit(key, question, mode, example_weeks)
    with slot:
        if st.session_state[key]:
            box = st.expander("Example questions")
        else:
            st.caption(EXAMPLES_LABEL)
            box = st.container()
        with box:
            for i, (question, example_weeks) in enumerate(EXAMPLES[mode]):
                st.button(f"{question} ({example_weeks} weeks)", key=f"{mode}_example_{i}")


def demo_card(slot, key):
    """The handoff demo, kept apart from the question box so it is not mistaken for its submit button."""
    if st.session_state.get("try_handoff"):  # read before drawing, like the examples
        question, demo_weeks = HANDOFF_DEMO
        submit(key, question, "mother", demo_weeks)
        response = st.session_state[key][-1]["response"]
        st.session_state["demo_code"] = response.handoff_code if response else None
    with slot, st.container(key="demo_card"):
        html(f'<p class="anc-demo-tag">Demo</p><p class="anc-demo-title">{DEMO_TITLE}</p><p class="anc-demo-text">{DEMO_TEXT}</p>')
        st.button("Try the handoff", key="try_handoff")
        if st.session_state.get("demo_code"):
            st.success(f"Paste **{st.session_state['demo_code']}** into the Midwife / CHW tab.")


def mother_tab(offline):
    key = "mother_history"
    examples_slot, demo_slot = st.container(), st.container()
    with st.container(key="ask_box"):
        weeks = st.number_input("Weeks of pregnancy (optional)", min_value=1, max_value=42, value=None, step=1, key="mother_weeks")
        weeks = int(weeks) if weeks is not None else None
        st.caption(WEEKS_HINT)
        question = st.chat_input("Ask a question about your pregnancy", key="mother_chat")
    if question:
        submit(key, question, "mother", weeks)
    demo_card(demo_slot, key)
    examples(examples_slot, key, "mother", offline)
    show_history(key, "mother")


def midwife_tab(offline):
    key = "midwife_history"
    with st.form("lookup", clear_on_submit=True):
        code = st.text_input("Look up a handoff code", placeholder="ANC-XXXX", key="lookup_code")
        if st.form_submit_button("Look up") and code.strip():
            submit(key, code.strip(), "midwife", None)
    slot = st.container()
    question = st.chat_input("Ask a question, or describe a client's symptoms", key="midwife_chat")
    if question:
        submit(key, question, "midwife", None)
    examples(slot, key, "midwife", offline)
    show_history(key, "midwife")


def footer():
    html(
        '<footer class="anc-footer">Prototype for the Gates Foundation AI Fellows case study. Not for clinical use. '
        f'<a href="{REPO_URL}" target="_blank" rel="noopener">View the code on GitHub</a></footer>'
    )


def main():
    st.set_page_config(page_title="ANC Bridge", page_icon=None, layout="centered")
    html(f"<style>{STYLE.read_text(encoding='utf-8')}</style>")
    st.error(BANNER)
    offline = offline_demo()
    if offline:
        st.info(OFFLINE_NOTICE)
    for key in ("mother_history", "midwife_history"):
        st.session_state.setdefault(key, [])
    hero()
    features()
    how_it_works()
    html('<p class="anc-heading">Ask <em>ANC Bridge</em></p><p class="anc-lead">Choose who you are, then ask a question.</p>')
    mother, midwife = st.tabs(["Mother", "Midwife / CHW"])
    with mother:
        mother_tab(offline)
    with midwife:
        midwife_tab(offline)
    footer()


main()
