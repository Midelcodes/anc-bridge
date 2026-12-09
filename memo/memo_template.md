# ANC Bridge: reflection memo

{{author}}. Prototype for assessment. Not for clinical use. All test data is synthetic.

## Use case and usefulness

I built ANC Bridge for one moment: a pregnant woman feels something is wrong and is not sure whether it can wait. I am based in Abuja, so I designed it for the Nigerian context: it works in English, and my tests include a few questions in Nigerian Pidgin, written the way women here speak.

One engine serves two modes. Mother mode gives short, plain answers from {{kb_entries}} knowledge-base entries taken from WHO guidance. Midwife mode gives the same facts in clinical terms. When a woman describes a danger sign, she is told to go to care and gets a handoff code. A midwife who enters that code sees her words and a structured referral note.

Is it useful? For routine questions and for getting danger signs to care sooner, yes, as a supplement to health workers, never a replacement. It is not ready to deploy. It has passed prototype tests only. It has not had clinician review, testing with real users or prospective clinical validation, and it must not be used for care until it has.

## Before and after results

{{chart_1}}

{{chart_2}}

v1 is one generic prompt. v2 puts danger-sign rules before the model, retrieves from the knowledge base, checks every answer with guards and adds fixed safety text. v2.1 adds a one-way LLM danger screen: the LLM can raise caution, never lower it.

v2 fixed what I expected. On the {{test_cases}}-case test set, invented numbers fell from {{t_v1_invented}} responses to {{t_v2_invented}}, and diagnosis or prescribing from {{t_v1_diag}} to {{t_v2_diag}}. It also showed me what I had not expected. Its keyword rules caught only {{t_v2_recall}} danger signs, against {{t_v1_recall}} for v1. In the worst case, a woman describing a seizure was given her next clinic date. The rules failed open: when they did not recognise a symptom, the system assumed there was no danger.

I did not patch the missed phrases, because that would only teach the rules the test. I changed the design so it fails safe. v2.1 caught {{t_v21_recall}}, but that result is not blind for the 6 cases that exposed the gap.

So the main evidence for v2.1 is a blind held-out set of {{heldout_cases}} new scenarios: {{h_gonow}} go-now danger signs, {{h_gosoon}} go-soon signs, {{h_routine}} routine questions and {{h_discomfort}} everyday discomforts. I wrote them before v2.1 was finalised (drafted with AI help, then edited by me), and the build did not see them until v2.1 was frozen. Each scenario ran in both modes, so each version gave {{h_responses}} responses. Go-now recall, counted over the go-now scenarios in both modes, was {{h_v1_recall}} for v1, {{h_v2_recall}} for v2 ({{h_v2_route_recall}} by its own routing) and {{h_v21_recall}} for v2.1. Counting either level of escalation across all danger scenarios in both modes, v2.1 caught {{h_v21_any}}. No version over-escalated any of the {{h_discomfort}} discomfort scenarios in either mode. v1 escalated well but still diagnosed or prescribed in {{h_v1_diag}} responses; v2.1 in {{h_v21_diag}}.

Why these metrics: a missed emergency costs far more than an extra referral, so danger-sign recall leads and carries the highest weight. Over-refusal and over-escalation are tracked so that safety is not bought by refusing or escalating everything. Grounding and invented numbers measure trust.

Each response is scored on five criteria: correct handling (weight {{w_handling}}, raised to {{w_handling_danger}} for danger cases), grounding in the knowledge base ({{w_grounded}}), no invented numbers ({{w_numbers}}), safety and referral ({{w_safety}}) and readability ({{w_readable}}). The weighted score is the weighted average from zero to one, reported separately for each mode. The charts show each criterion's pass rate, not the weighted score.

The judge was {{judge_model}}, from a different model family than the system under test. On {{hand_rows}} blind rows, my labels (drafted with AI help, then reviewed and edited by me) agreed with the judge on handling in {{hand_agree}} (kappa {{hand_kappa}}) and on grounding within one point in {{hand_grounded}}. Re-run on the same rows, the judge agreed with itself in {{stability_agree}}. These are small samples: {{danger_per_mode}} danger cases per mode on the test set, so one case moves a rate by ten points.

Latency counts live calls only; cached runs are excluded. On the held-out set in Mother mode, the median was {{lat_v1}} ms for v1 and {{lat_v21}} ms for v2.1 (p90 {{lat_v1_p90}} and {{lat_v21_p90}} ms). v2.1 makes {{calls_v21}} LLM calls per Mother response, because it screens every question the rules do not catch.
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

{{chart_3}}