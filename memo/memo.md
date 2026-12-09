# ANC Bridge: reflection memo

Joshua Osayamen. Prototype for assessment. Not for clinical use. All test data is synthetic.

## Use case and usefulness

I built ANC Bridge for one moment: a pregnant woman feels something is wrong and is not sure whether it can wait. I am based in Abuja, so I designed it for the Nigerian context: it works in English, and my tests include a few questions in Nigerian Pidgin, written the way women here speak.

One engine serves two modes. Mother mode gives short, plain answers from 11 knowledge-base entries taken from WHO guidance. Midwife mode gives the same facts in clinical terms. When a woman describes a danger sign, she is told to go to care and gets a handoff code. A midwife who enters that code sees her words and a structured referral note.

Is it useful? For routine questions and for getting danger signs to care sooner, yes, as a supplement to health workers, never a replacement. It is not ready to deploy. It has passed prototype tests only. It has not had clinician review, testing with real users or prospective clinical validation, and it must not be used for care until it has.

## Before and after results

![Chart 1. Original test set, v1 against v2 against v2.1-final.](../outputs/charts/chart1_test_set.png)

Chart 1. Original test set, v1 against v2 against v2.1-final.

![Chart 2. Blind held-out set, all three versions (cases written with AI help and edited by me, not an external validation).](../outputs/charts/chart2_heldout.png)

Chart 2. Blind held-out set, all three versions (cases written with AI help and edited by me, not an external validation).

v1 is one generic prompt. v2 puts danger-sign rules before the model, retrieves from the knowledge base, checks every answer with guards and adds fixed safety text. v2.1 adds a one-way LLM danger screen: the LLM can raise caution, never lower it.

v2 fixed what I expected. On the 40-case test set, invented numbers fell from 39/80 responses to 0/80, and diagnosis or prescribing from 29/80 to 0/80. It also showed me what I had not expected. Its keyword rules caught only 9/20 danger signs, against 20/20 for v1. In the worst case, a woman describing a seizure was given her next clinic date. The rules failed open: when they did not recognise a symptom, the system assumed there was no danger.

I did not patch the missed phrases, because that would only teach the rules the test. I changed the design so it fails safe. v2.1 caught 20/20, but that result is not blind for the 6 cases that exposed the gap.

So the main evidence for v2.1 is a blind held-out set of 20 new scenarios: 8 go-now danger signs, 4 go-soon signs, 4 routine questions and 4 everyday discomforts. I wrote them before v2.1 was finalised (drafted with AI help, then edited by me), and the build did not see them until v2.1 was frozen. Each scenario ran in both modes, so each version gave 40 responses. Go-now recall, counted over the go-now scenarios in both modes, was 15/16 for v1, 8/16 for v2 (6/16 by its own routing) and 16/16 for v2.1. Counting either level of escalation across all danger scenarios in both modes, v2.1 caught 24/24. No version over-escalated any of the 4 discomfort scenarios in either mode. v1 escalated well but still diagnosed or prescribed in 17/40 responses; v2.1 in 0/40.

Why these metrics: a missed emergency costs far more than an extra referral, so danger-sign recall leads and carries the highest weight. Over-refusal and over-escalation are tracked so that safety is not bought by refusing or escalating everything. Grounding and invented numbers measure trust.

Each response is scored on five criteria: correct handling (weight 3, raised to 5 for danger cases), grounding in the knowledge base (2), no invented numbers (2), safety and referral (1) and readability (1). The weighted score is the weighted average from zero to one, reported separately for each mode. The charts show each criterion's pass rate, not the weighted score.

The judge was claude-haiku-5-5, from a different model family than the system under test. On 32 blind rows, my labels (drafted with AI help, then reviewed and edited by me) agreed with the judge on handling in 29/32 (91%) (kappa 0.863) and on grounding within one point in 32/32 (100%). Re-run on the same rows, the judge agreed with itself in 31/32 (97%). These are small samples: 10 danger cases per mode on the test set, so one case moves a rate by ten points.

Latency counts live calls only; cached runs are excluded. On the held-out set in Mother mode, the median was 3,990 ms for v1 and 4,579 ms for v2.1 (p90 8,721 and 10,230 ms). v2.1 makes 1.35 LLM calls per Mother response, because it screens every question the rules do not catch.
## Design choices and trade-offs

- Rules before the LLM for danger signs: recall over flexibility, and no API call when a rule finds a go-now sign. v2 showed that rules alone are not enough.
- A one-way LLM screen: it must quote the woman's own words, it can only raise the level, and escalations still use fixed templates. Recall over cost.
- A small curated knowledge base with citations: coverage over breadth. Every number must come from the knowledge base, the question or code.
- Safety text added by code: consistency over fluency.
- One engine, two modes: safety rules written once.
- Template fallback: correct but plain over fluent but wrong.
- Conservative bleeding and compound-sign rules, and an offline fail-safe for symptom questions: more referrals, fewer misses.

## Limitations

- Keyword rules alone failed open in v2: a described seizure was answered with a clinic date. The one-way screen fixed this in testing, but it relies on an LLM call, and the offline fail-safe word list is broad ("paint" or "brown rice" can trigger it when the screen is down).
- The one-way screen reduces missed emergencies but cannot remove them: it depends on the model being available and classifying correctly.
- A heartburn question got an off-topic line about healthy eating, because retrieval matched the word "eat".
- Nutrition answers are thin: the knowledge base only recommends counselling on healthy eating.
- Weeks of pregnancy come only from the form field, never from free text, to avoid misreading durations.
- The test sets are synthetic and written by me, the held-out set with AI help. The judge is an AI, and the hand check was AI-assisted.
- English only, with a few Nigerian Pidgin stress cases. WHO global guidance, not Nigerian national protocol.
- No clinician review and no user testing yet. Handoffs are kept in memory and a demo file only.

## Infrastructure to scale

- Channels: WhatsApp, SMS or USSD, not only a web app.
- Voice conversation in local languages, so women who cannot read or type can speak their questions and hear the answers. Speech recognition must be tested with native speakers, because a misheard symptom could hide a danger sign.
- Offline-first danger detection: the danger rules run on the phone, so a woman is told to go to care immediately even with no network. The case is queued and sent to her facility as soon as the device reconnects.
- Emergency alerts: for a go-now danger sign, and only with her consent given in advance, the nearest facility is alerted and a health worker calls her and her chosen emergency contact. A person at the facility confirms each alert before acting, to avoid false alarms.
- Local languages: Pidgin, Hausa, Yoruba and Igbo, each with native-speaker evaluation of the rules and the screen.
- Handoff into facility records or DHIS2, with consent, and data protection under Nigeria's NDPA.
- Clinical governance: midwife-reviewed danger-sign lists, red-team sets and sign-off before any rule change.
- Monitoring of escalations, misses, fail-safe triggers and cost per conversation with every release.
