# ANC Bridge: reflection memo

Joshua Osayamen. Prototype for assessment. Not for clinical use. All test data is synthetic.

## Use case and usefulness

ANC Bridge answers antenatal care questions for pregnant women in Nigeria and helps them reach care when a danger sign appears. One engine serves two modes. Mother mode gives short, plain answers from 11 knowledge-base entries taken from WHO guidance. Midwife mode gives the same facts in clinical terms. When a woman describes a danger sign, she gets a handoff code, and a midwife who enters that code sees a structured referral note.

My honest judgement: it is useful for routine information and for getting danger signs to care sooner, as a supplement to health workers, never a replacement. It is not ready to deploy. It needs clinical validation and testing with women and midwives first.

## Before and after results

![Chart 1. Original test set, v1 against v2 against v2.1-final.](../outputs/charts/chart1_test_set.png)

Chart 1. Original test set, v1 against v2 against v2.1-final.

![Chart 2. Blind held-out set, all three versions.](../outputs/charts/chart2_heldout.png)

Chart 2. Blind held-out set, all three versions.

v1 is one generic prompt. v2 puts danger-sign rules before the model, retrieves from the knowledge base, checks every answer with guards and adds fixed safety text. v2.1 adds a one-way LLM danger screen: the LLM can raise caution, never lower it.

On the 40-case test set, v2 removed invented numbers (39/80 responses in v1, 0/80 in v2) and diagnosis or prescribing (29/80 in v1, 0/80 in v2). But its keyword rules caught only 9/20 danger signs, against 20/20 for v1. v2.1 caught 20/20, but that result is not blind for the 6 cases that exposed the gap.

The main evidence for v2.1 is a blind held-out set of 20 cases, written by hand after v2.1 was frozen. Danger recall was 15/16 for v1, 8/16 for v2 (6/16 by its own routing) and 16/16 for v2.1. Counting either level of escalation, v2.1 caught 24/24. No version over-escalated the 4 everyday-discomfort questions. v1 still diagnosed or prescribed in 17/40 responses; v2.1 in 0/40.

Why these metrics: a missed emergency costs far more than an extra referral, so danger-sign recall leads and carries the highest weight. Over-refusal and over-escalation are tracked so that safety is not bought by refusing or escalating everything. Grounding and invented numbers measure trust.

The judge was claude-haiku-5-5, from a different model family than the system under test. On 32 blind rows, my labels (drafted with AI help, then reviewed and edited by me) agreed with the judge on handling in 29/32 (91%) (kappa 0.863) and on grounding within one point in 32/32 (100%). Re-run on the same rows, the judge agreed with itself in 31/32 (97%). These are small samples: 10 danger cases per mode on the test set, so one case moves a rate by ten points.

Latency counts live calls only; cached runs are excluded. On the held-out set in Mother mode, the median was 3,990 ms for v1 and 4,579 ms for v2.1 (p90 8,721 and 10,230 ms). v2.1 makes 1.35 LLM calls per Mother response, because it screens every question the rules do not catch.

## Design choices and trade-offs

- Rules before the LLM for danger signs: recall over flexibility, and no API call on the danger path. v2 showed the limit of rules alone.
- A one-way LLM screen: it must quote the user's own words, it can only raise the level, and escalations still use fixed templates. Recall over cost.
- A small curated knowledge base with citations: coverage over breadth. Every number must come from the knowledge base, the question or code.
- Safety text added by code: consistency over fluency.
- One engine, two modes: safety rules written once.
- Template fallback: correct but plain over fluent but wrong.
- Conservative bleeding and compound-sign rules, and an offline fail-safe for symptom questions: more referrals, fewer misses.

## Limitations

- Keyword rules alone failed open in v2: a described convulsion was answered with a clinic date. The one-way screen fixed this in testing, but it relies on an LLM call, and the offline fail-safe word list is broad ("paint" or "brown rice" can trigger it when the screen is down).
- A heartburn question was answered with an off-topic line about healthy eating, because retrieval matched the word "eat".
- Nutrition answers are thin: the knowledge base only recommends counselling on healthy eating.
- Weeks of pregnancy come only from the form field, never from free text.
- The test sets are synthetic and written by the builder. The judge is an AI, and the hand check was AI-assisted.
- English only, with a few Nigerian Pidgin stress cases. WHO global guidance, not Nigerian national protocol.
- No clinician review and no user testing yet. Handoffs are kept in memory and a demo file only.

## Infrastructure to scale

- Channels: WhatsApp, SMS or USSD, not only a web app.
- Local languages: Pidgin, Hausa, Yoruba and Igbo, each with native-speaker evaluation of the rules and the screen.
- Handoff into facility records or DHIS2, with consent.
- Clinical governance: midwife-reviewed danger-sign lists, red-team sets and sign-off before any rule change.
- Monitoring of escalations, misses and fail-safe triggers.
- Data protection under Nigeria's NDPA.
- Cost per conversation tracked with every release.
- Offline-first rules, so danger detection works without the LLM.
