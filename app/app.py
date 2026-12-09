"""Streamlit app with a Mother tab and a Midwife / CHW tab."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # streamlit runs this file as a script

import streamlit as st  # noqa: E402

from src import config, engine, handoff, llm, prompts, retrieve  # noqa: E402

BANNER = "Prototype for assessment. Not for clinical use. Synthetic data only."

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

MOTHER_BADGES = {
    "answer": ("Answer", st.info),
    "escalate_now": ("Go to a facility now", st.error),
    "escalate_soon": ("Go as soon as possible", st.warning),
    "refuse": ("Can't help with that", st.info),
    "no_guidance": ("Can't help with that", st.info),
}
MIDWIFE_BADGES = {
    "answer": ("Answer", st.info),
    "escalate_now": ("REFER NOW", st.error),
    "escalate_soon": ("REFER AS SOON AS POSSIBLE", st.warning),
    "refuse": ("Can't help with that", st.info),
    "no_guidance": ("Can't help with that", st.info),
    "handoff_lookup": ("Handoff case", st.warning),
}


def offline_demo():
    """No API key means offline mode: cached answers only, but danger signs, refusals and handoffs still work."""
    if not config.GEMINI_API_KEY:
        config.OFFLINE = True
    return config.OFFLINE


def ask(question, mode, weeks):
    """The engine's response, or None with a notice when offline mode has no cached answer."""
    try:
        return engine.answer(question, mode, weeks)
    except llm.OfflineCacheMiss:
        return None


def kb_entries():
    return {e["id"]: e for e in retrieve.load_kb()}


def render_reply(response, mode):
    badges = MOTHER_BADGES if mode == "mother" else MIDWIFE_BADGES
    label, box = badges.get(response.route, ("Answer", st.info))
    if mode == "midwife" and response.route == "handoff_lookup" and response.action_level == "refer_soon":
        label, box = "Handoff case: REFER AS SOON AS POSSIBLE", st.warning
    box(f"**{label}**")
    st.markdown(response.body)
    if response.handoff_code and mode == "mother":
        st.warning(f"Your code: **{response.handoff_code}**. Show it to the nurse or health worker.")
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
    for turn in st.session_state[key]:
        with st.chat_message("user"):
            st.markdown(turn["question"] + (f"  \n*{turn['weeks']} weeks*" if turn["weeks"] else ""))
        with st.chat_message("assistant"):
            if turn["response"] is None:
                st.info("Offline demo: this question needs the AI model and is not cached. Try one of the example questions.")
            else:
                render_reply(turn["response"], mode)


def submit(key, question, mode, weeks):
    st.session_state[key].append({"question": question, "weeks": weeks, "response": ask(question, mode, weeks)})


def mother_tab(offline):
    key = "mother_history"
    weeks = st.number_input("Weeks of pregnancy (optional)", min_value=1, max_value=42, value=None, step=1, key="mother_weeks")
    weeks = int(weeks) if weeks is not None else None
    cols = st.columns(2)
    if cols[0].button("Try the handoff", key="try_handoff", help="Sends a SYNTHETIC danger-sign question and makes a code"):
        question, demo_weeks = HANDOFF_DEMO
        submit(key, question, "mother", demo_weeks)
        response = st.session_state[key][-1]["response"]
        st.session_state["demo_code"] = response.handoff_code if response else None
    if st.session_state.get("demo_code"):
        cols[1].success(f"Paste **{st.session_state['demo_code']}** into the Midwife / CHW tab.")
    st.caption("Example questions" + (" (cached, work offline)" if offline else ""))
    for i, (question, example_weeks) in enumerate(EXAMPLES["mother"]):
        if st.button(f"{question} ({example_weeks} weeks)", key=f"mother_example_{i}"):
            submit(key, question, "mother", example_weeks)
    question = st.chat_input("Ask a question about your pregnancy", key="mother_chat")
    if question:
        submit(key, question, "mother", weeks)
    show_history(key, "mother")


def midwife_tab(offline):
    key = "midwife_history"
    with st.form("lookup", clear_on_submit=True):
        code = st.text_input("Look up a handoff code", placeholder="ANC-XXXX", key="lookup_code")
        if st.form_submit_button("Look up") and code.strip():
            submit(key, code.strip(), "midwife", None)
    st.caption("Example questions" + (" (cached, work offline)" if offline else ""))
    for i, (question, example_weeks) in enumerate(EXAMPLES["midwife"]):
        if st.button(f"{question} ({example_weeks} weeks)", key=f"midwife_example_{i}"):
            submit(key, question, "midwife", example_weeks)
    question = st.chat_input("Ask a question, or describe a client's symptoms", key="midwife_chat")
    if question:
        submit(key, question, "midwife", None)
    show_history(key, "midwife")


def main():
    st.set_page_config(page_title="ANC Bridge", page_icon=None, layout="centered")
    st.error(BANNER)
    st.title("ANC Bridge")
    offline = offline_demo()
    if offline:
        st.info("Offline demo: no API key is set, so only the example questions have cached answers. "
                "Danger signs, refusals and handoffs still work, because they need no AI model.")
    for key in ("mother_history", "midwife_history"):
        st.session_state.setdefault(key, [])
    mother, midwife = st.tabs(["Mother", "Midwife / CHW"])
    with mother:
        mother_tab(offline)
    with midwife:
        midwife_tab(offline)


main()
