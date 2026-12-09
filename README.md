# ANC Bridge

Prototype for assessment. Not for clinical use.

Work in progress. Built in phases from `BUILD_PROMPT.md`; see `BUILD_LOG.md` for progress.

## Architecture notes

Code decides safety, the KB decides facts, the LLM only phrases.

**The LLM can raise caution, never lower it.** (v2.1-final, branch `v2.1`.) Danger-sign rules run first, with no API call. If they find refer_now, nothing else runs. Otherwise a one-way LLM screen reads the question against the text of KB-09, KB-10 and KB-11. The screen must quote the user's own words; a quote that is not in the text is rejected. With no rule match the screen can add an escalation; after a refer_soon match it can only raise it to refer_now. Escalations still use the fixed templates and handoff code. The screen has 30 seconds and one retry. If it gives no usable answer, a question with symptom words is sent to the health centre as soon as possible rather than answered or refused.
