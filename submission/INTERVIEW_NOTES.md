# ANC Bridge: notes for the technical screen

Numbers are from `outputs/metrics.json` (test set) and `outputs/heldout/metrics.json` (held-out set).

## The pipeline in five sentences

1. A question comes in with a mode (Mother or Midwife) and optional weeks of pregnancy, and is checked for length and range.
2. Danger-sign rules run first with no API call; if they find a go-now sign, the woman gets a fixed escalation message and a handoff code, and nothing else runs.
3. Otherwise a one-way LLM screen reads the question against KB-09 to KB-11 only; it must quote her words and can only raise the level, and if it fails, a question with symptom words is escalated soon anyway.
4. If there is no danger, rules refuse diagnosis, prescribing, out-of-scope and injection; everything else retrieves up to two KB entries, adds any schedule fact computed by code, and asks Gemini to phrase only those passages as JSON.
5. Guards check numbers, diagnosis language, citations, length and reading grade, retry with the problem list, fall back to the KB text verbatim, and code adds the safety footer.

## Why danger signs are rules

- A missed emergency is the worst failure, so detection must not depend on a network call, a rate limit or a model's mood.
- Rules are fast, free, offline and auditable: a midwife can read `danger_signs.yaml` and say what is missing.
- v2 proved their limit: keyword rules caught only 9/20 on the test set and failed open, so a described seizure got a clinic date. v2.1 keeps rules first and adds a screen that can only add caution, with a fail-safe if it is down. On the blind held-out set: 16/16.

## How the number guard works

- Allowed numbers = every number in the retrieved KB passages, in her question, in her weeks, and in any fact code computed (for example the next contact week).
- KB citations like `[KB-03]` are stripped first; then every number in the draft is parsed (including "1,000" and "0.4") and checked against that set.
- Any unknown number goes back to the model as a named problem ("numbers not in the passages: 100"), up to 3 attempts, then the answer falls back to the KB text verbatim.
- Result: invented numbers 0/80 for v2 and v2.1-final, against 39/80 for v1.

## The three weakest results, and what would fix each

1. **Keyword rules failed open in v2** (danger recall 9/20 on the test set, 8/16 on the held-out set). Fixed by design in v2.1 (16/16 held-out). Next: midwife-reviewed sign lists and native-speaker red-team sets, so the screen is a backstop, not the main detector.
2. **The fail-safe word list is broad** ("paint", "brown rice", "moving house" escalate when the screen is down). Fix: whole-word symptom phrases, and a short local symptom classifier for offline use, tested against a discomfort set like HO-17 to HO-20.
3. **Off-topic or thin answers**: the heartburn question got a healthy-eating line, because "eat" matched KB-04, and nutrition answers are thin because KB-04 only says "counselling". Fix: a topic check between the question and the retrieved entry before generating, and a larger, clinician-reviewed KB.

## With one more week

- Clinician review of the danger-sign list, the screen prompt and every template, with a midwife.
- A Pidgin and Hausa evaluation set written by native speakers, and the rules and screen measured on it.
- A WhatsApp prototype of Mother mode and the handoff.
- Fixes for the fail-safe word list and the off-topic retrieval, as v2.2, evaluated on a new blind set.

## "Why not just a bigger model?"

A bigger model makes fewer mistakes, but it still decides safety by sampling, and v1 shows the failure mode: it escalated well but diagnosed or prescribed in 17/40 held-out responses and invented numbers in 18/40. ANC Bridge puts the safety decisions in code and the facts in a checked knowledge base, so the model only phrases them; a bigger model could improve phrasing and the screen, but it would not replace the rules, guards and footer.

## "How would you validate this clinically?"

First, midwives and obstetricians in Nigeria review the knowledge base, danger-sign rules and templates against national protocol, and write a red-team set of real-world phrasings in English, Pidgin, Hausa, Yoruba and Igbo, with recall measured before anything else. Then a supervised pilot with consent and ethics approval, where every escalation and a sample of answers are reviewed by a clinician, and misses, over-referrals and time-to-care are tracked before any wider use.
