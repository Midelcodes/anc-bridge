# ANC Bridge

Prototype for assessment. Not for clinical use.

Work in progress. Built in phases from `BUILD_PROMPT.md`; see `BUILD_LOG.md` for progress.

## Architecture notes

Code decides safety, the KB decides facts, the LLM only phrases.

**The LLM can raise caution, never lower it.** (v2.1, branch `v2.1`.) Danger-sign rules run first, with no API call. Only when they find nothing does a one-way LLM screen read the question against the text of KB-09, KB-10 and KB-11. The screen must quote the user's own words. A quote that is not in the text is rejected. The screen can only add an escalation, and escalations still use the fixed templates and handoff code. If the screen fails, times out or has no cached result offline, a question with symptom words is sent to the health centre as soon as possible rather than answered or refused.
