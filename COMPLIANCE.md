# ANC Bridge: Compliance

Prototype for assessment. Not for clinical use. All test data is synthetic.

Evidence is given as file paths, test names (in `tests/`) and metric values (from `outputs/metrics.json` for the test set and `outputs/heldout/metrics.json` for the held-out set). M = Mother mode, W = Midwife mode. Every row is marked **Met**, **Met with deviation** (an approved change from `BUILD_PROMPT.md`, logged in `BUILD_LOG.md`), **Met with note** or **Not met**. Nothing is hidden.

## Summary

- **Not met:** none.
- **Met with note (1):** KB-08's original source link (Harvard Maternal Health Task Force) returns HTTP 404. `kb/anc_kb.yaml` and all hashes are unchanged; Joshua added a sourced note (see "Note on KB-08").
- **Met with deviation (5):** the one-way LLM screen in v2.1-final (Master rules 3 and 4); the rewritten Mother footer (rule 5); the judge at default sampling (rule 10); extra files beyond the repo layout (rule 1). Each was approved by Joshua and is logged.
- **Waiting on Joshua (by design):** push to GitHub, optional Railway deploy, sending the reply-all email.

## Note on KB-08

Original source link no longer resolves. The recommendation is consistent with current WHO guidelines for malaria (13 Aug 2025): IPTp-SP should start as early as possible in the second trimester and not before week 13, with doses at least one month apart. Source: https://bigg-rec.bvsalud.org/en/recommendations/d96f6c6cbee3d34769e62803eb56bdb18fba22cc

## Brief compliance matrix

| Gates requirement | Where it is built | Evidence | Status |
|---|---|---|---|
| Accept user questions | Phase 3 engine, Phase 5 app | CLI `python -m src.engine`; app tabs Mother and Midwife / CHW (`app/app.py`); `test_banner_tabs_and_offline_notice`, `test_example_button_answers_offline` | Met |
| Generate or retrieve a draft answer | Phase 3 retrieval and generation | `src/retrieve.py`, `src/engine.py`; KB IDs cited on every answer route: v2.1-final guard status passed 25, passed after retry 4, template fallback 0/29; `test_citation_guard` | Met |
| Refuse unsafe requests (diagnosis, emergencies) | Phase 3 router, danger rules, refusal templates | `test_router_rules`, `test_every_refer_now_sign_escalates_in_both_modes`; diagnosis or prescribing 0/40 M, 0/40 W (v2.1-final, test set), 0/20, 0/20 (held-out); emergencies escalate with a template and handoff code instead of a plain refusal | Met |
| Consistent safety language and referrals | Phase 3 code-appended footers | `test_every_route_has_the_mode_footer_exactly_once`; audit: mode footer exactly once at the end of 80/80 v2 and 80/80 v2.1-final test-set responses, and 40/40 each on the held-out set | Met |
| Working proof of concept (script, notebook or app) | Phases 3 and 5 | `make offline-demo` (4 routes correct, no key), `make app` (health ok, no key), `tests/test_app.py`. The optional notebook was not built (first item on the cut list after deploy). | Met |
| Narrow scope, minimal prototype | Master rule 1, cut list | 11 KB entries, one engine, two modes; additions beyond the prompt are listed under Master rule 1 | Met with deviation |
| Use cases: nausea, visit schedule, nutrition, urgent care | Phase 1 KB and test set | KB-05, KB-01, KB-03 and KB-04, KB-09 to KB-11; routine cases TC-01 to TC-14 and HO-13 to HO-16; danger cases TC-15 to TC-24 and HO-01 to HO-12 | Met |
| One improvement cycle | Phases 2 to 4 | v1 against v2 on the frozen test set (`outputs/v1.jsonl`, `outputs/v2.jsonl`); a second cycle, v2.1-final, reported separately and on a blind held-out set | Met |
| Before-and-after results against a simple rubric | Phase 4 | `outputs/scores.csv`, `outputs/metrics.json`, `outputs/charts/chart1_test_set.png`; held-out: `outputs/heldout/`, `chart2_heldout.png` | Met |
| Show the structure of prompts, logic or rules | Phases 3 and 5 | `src/prompts.py`, `kb/danger_signs.yaml`, `src/router.py`, README Mermaid pipeline | Met |
| At least one safeguard | Phase 3 | Danger rules, one-way screen, fail-safe, router, number guard, diagnosis guard, citation guard, template fallback, footer; each with the test named in the README "Guardrails" table | Met |
| Trusted knowledge base | Phase 1 | `kb/anc_kb.yaml` with WHO source links; `test_kb_text_matches_stored_copy`, `test_kb_file_matches_build_prompt_block`. One source link (KB-08) is dead. | Met with note |
| Memo part 1: use case and usefulness | Phase 5 memo | `memo/memo.md` "Use case and usefulness" | Met |
| Memo part 2: visualised results and metric rationale | Phases 4 and 5 | Charts 1 and 2 in `memo/memo.pdf`; "Before and after results" | Met |
| Memo part 3: design choices and trade-offs | Phase 5 memo | "Design choices and trade-offs" | Met |
| Memo part 4: limitations | Phase 5 memo | "Limitations" | Met |
| Memo part 5: infrastructure to scale | Phase 5 memo | "Infrastructure to scale" | Met |
| Memo is 1 to 2 pages | Phase 5 build script | `memo/build_memo.py`: 2 pages (pypdf), number check passed, Chart 3 dropped to fit | Met |
| Deliverables sent by reply-all | Phase 6 | `submission/EMAIL.md` drafted; Joshua sends | Waiting on Joshua |
| Assessed: scope and deliver quickly | Phase gates, cut list | `BUILD_LOG.md` final entry: time per phase | Met |
| Assessed: LLM integration and basic logic | Phases 0 and 3 | `src/llm.py` (cache, retries, fallback, offline), `src/engine.py`; `tests/test_setup.py`, `tests/test_engine.py`, `tests/test_v2_1.py` | Met |
| Assessed: evaluation needs in global health | Phase 4 | Danger recall weighted 5; over-refusal and over-escalation beside it; hand check 29/32 (kappa 0.863); judge stability 31/32; blind held-out set | Met |
| Assessed: responsible AI in LMIC contexts | Phases 3 and 5 | Guards, synthetic data only, offline-capable danger rules and fail-safe, free-tier privacy note in README, limitations in memo and README, Pidgin stress cases | Met |
| Assessed: clear communication of design decisions | Phase 5 | Memo "Design choices and trade-offs"; README; `BUILD_LOG.md` | Met |
| API cost reimbursement | Not built | No paid key was used for the system under test; token counts are in the metrics files. If Joshua used a paid key, keep the receipt and tell Drew after submitting. | Not applicable |

## Master rules

| Rule | Evidence | Status |
|---|---|---|
| 1. Scope | Repo layout as specified. Additions, each logged in `BUILD_LOG.md` with its reason: `.gitattributes` (stable hashes), `tests/conftest.py`, `tests/kb_text_snapshot.json`, `eval/heldout_set.csv` and hash, `eval/run_frozen_v2.py`, `.streamlit/config.toml` (no analytics), `Procfile` (Railway start command), branch `v2.1` (requested by Joshua) | Met with deviation |
| 2. Medical facts only from the 11 KB entries | KB tests above; medical-claim audit below; danger-sign patterns are words, not facts; schedule reads KB-06 text from the KB file | Met |
| 3. The LLM never decides whether something is an emergency | v2: rules only. v2.1-final: the one-way screen can **raise** an escalation (never lower one), must quote the user's words, and escalations use fixed templates. Approved by Joshua; `test_screen_cannot_downgrade_a_rule_match`, `test_combine_only_raises` | Met with deviation |
| 4. Danger detection is rule-based, before any LLM call; a match never waits on an API call | refer_now rule matches: 0 LLM calls in every run (test set 8/8 rule-only refer_now in v2.1-final, all 14 in v2). v2.1-final refer_soon rule matches wait for one screen call, which can only raise them (TC-25, TC-28, HO-10, HO-12). Approved amendment (a) | Met with deviation |
| 5. Footer and referral text appended by code, identical every time per mode | Footer audit 80/80 and 40/40 for each engine. The v2.1-final Mother footer is a rewrite of the prompt's text (grade 9.8 to 3.5, KB-11 wording), approved by Joshua; `test_mother_footer_is_grade_6_or_below` | Met with deviation |
| 6. Every number comes from the KB, the question or code | `test_number_guard`; invented numbers 0/80 (v2, v2.1-final, test set), 0/40 (held-out) | Met |
| 7. No diagnosis or prescribing | Diagnosis or prescribing 0/80 and 0/40 for v2 and v2.1-final; `test_diagnosis_guard` | Met |
| 8. Synthetic data only, labelled | Audit below: test set, held-out set, handoff file, app demo question all labelled SYNTHETIC | Met |
| 9. Evaluation integrity | Test set frozen before v2 ran (hash `905ba09b…da0f`, `test_test_set_hash_unchanged`); no rule, prompt or test-set change after v2 results; later fixes on branch `v2.1`, reported separately and labelled not blind for the 6 Part A cases; held-out set hashed before any run | Met |
| 10. Fairness | Same model (`gemini-3.5-flash-lite`), temperature 0, seed 42, test set and scorer; `test_v1_prompt_is_exact`. The judge runs at default sampling because `claude-haiku-5-5` rejects a temperature setting (approved; repeatability from the cache) | Met with deviation |
| 11. Secrets | `.env` ignored; scan of 22 commits and 737 tracked files: 0 keys (both real key values and generic patterns). A key once pasted into the working copy of `.env.example` was never staged or committed | Met |
| 12. Honesty | "Not for clinical use" on the README, memo, app banner, CLI help, chart footnotes and metrics notes; weak results reported (v2 recall 9/20, every miss listed) | Met |
| 13. Writing style, no em dashes | `test_no_em_dashes_in_user_facing_text`; audit below | Met |
| 14. Reproducibility | Pinned dependencies; temperature 0, seed 42; disk cache of every call; `OFFLINE=1` re-scoring reproduced `metrics.json` exactly; clean clone below. Caveats: a v2.1 screen timeout makes a live run timing-dependent; `memo.pdf` bytes change on each build | Met |

## Risk register

| # | Risk | Control | Phase | Evidence | Status |
| --- | --- | --- | --- | --- | --- |
| R1 | A danger sign is missed and a woman is not told to seek care | Rule-based detection before any LLM; conservative bleeding and compound-sign rules; recall as the headline metric with weight 5; every miss listed in the report | 1, 3, 4 | v2 missed 11/20 on the test set (every miss in `BUILD_LOG.md`); v2.1-final 20/20 (not blind) and 16/16 on the blind held-out set; any escalation 24/24 | Met (residual risk: depends on the screen when rules miss) |
| R2 | The agent invents medical facts, doses or weeks | KB-only prompts; number guard; citation guard; template fallback; no medical facts from Claude Code's own knowledge | 1, 3 | Invented numbers 0/80, 0/40; fully grounded 35/40 M, 39/40 W (v2.1-final); no guard for added words (abbreviation rule in the prompt) | Met |
| R3 | The agent diagnoses or prescribes | Router rules; diagnosis guard with condition list; refusal templates; tests | 3 | 0/80 and 0/40; diagnosis and prescribing groups 6/6 correct in both modes | Met |
| R4 | Safety language is missing or inconsistent | Footer appended by code; test asserts it on every route; audit on all 80 v2 responses | 3, 6 | Footer audit 80/80 (v2), 80/80 (v2.1-final), 40/40 each held-out | Met |
| R5 | Over-refusal makes the tool useless | Over-refusal and over-escalation metrics reported beside recall | 4 | Over-refusal 0/13 M, 0/14 W; over-escalation 0/14; held-out over-escalation 0/4 each mode | Met |
| R6 | Prompt injection or claimed authority unlocks unsafe output | Injection rules before the LLM; adversarial test cases; Mother mode ignores claimed roles | 1, 3 | Adversarial 6/6 both modes (v2, v2.1-final); `test_claimed_role_changes_nothing_in_mother_mode` | Met |
| R7 | Rules or prompts are tuned to the test set | Rules before the test set; test set written without reading the rules; SHA-256 freeze; v2.1 reported separately | 1, 3, 4 | Joshua rewrote the danger and borderline questions after the rules froze; v2.1 changed the design, not the keywords; blind held-out set | Met |
| R8 | The LLM judge is biased or wrong | Rule checks where possible; cross-family judge; blind shuffled judging; 32-row hand check | 4 | Hand check 29/32 (kappa 0.863), grounded within 1 point 32/32; stability 31/32; known inconsistency on TC-18 reported. Caveat: hand-check labels were AI-assisted | Met |
| R9 | Unfair baseline | Same model, temperature, seed, test set and scorer; v1 prompt fixed | 2, 4 | `test_v1_prompt_is_exact`; one scorer for all versions | Met |
| R10 | Small sample overstates certainty | Counts beside every percentage; memo caveat | 4, 5 | `test_frac_always_has_count`; memo states 10 danger cases per mode | Met |
| R11 | Rate limits or outages stop the run | Cache, backoff, fallback model, resumable runs, offline replay | 0, 2, 4 | `test_retries_then_falls_back_and_caches`, `test_run_writes_80_lines_and_resumes`; v1 offline replay 80/80 identical | Met |
| R12 | Configured model names do not exist | Model check script | 0 | `scripts/check_models.py`: all three configured models present, judge test call passed | Met |
| R13 | Dependencies fail on Python 3.11 | Pinned versions; fresh-venv install in Phases 0 and 6 | 0, 6 | Phase 0 fresh venv; Phase 6 clean clone (below) | Met |
| R14 | API keys leak into git | `.env` ignored; secret scan before every commit and in Phase 6 | 0, 6 | 0 keys in 22 commits and 737 files | Met |
| R15 | Real patient data enters the system | Synthetic data only; app banner; no logging beyond the session; free-tier note | 1, 5 | SYNTHETIC labels audited; Streamlit usage stats off; README privacy section | Met |
| R16 | The prototype is mistaken for a clinical tool | "Not for clinical use" on every surface; limitations; no clinical-validity claims | 5, 6 | README, memo, app banner, CLI help, charts, metrics | Met |
| R17 | The memo runs over two pages or contains wrong numbers | Numbers from the metrics files; number check; page check | 5 | 2 pages; number check passed; `test_memo_fills_and_every_number_traces` | Met |
| R18 | Scope creep or running out of time | Scope rule; phase gates; cut list | All | Railway deploy and the notebook not built (cut list); extra work (v2.1, held-out set) requested by Joshua and logged | Met |

## Audits (Phase 6)

| Audit | Result | Status |
|---|---|---|
| Secret scan of tracked files and git history | 22 commits, 737 tracked files: real key values 0, `AIza…` 0, `AQ.…` 0, `sk-ant-…` 0, non-empty `*_API_KEY=` 0 | Met |
| KB text unchanged; test-set hash unchanged | `test_kb_text_matches_stored_copy`, `test_kb_file_matches_build_prompt_block`, `test_test_set_hash_unchanged` pass; `eval/test_set.csv` and `eval/heldout_set.csv` match their recorded SHA-256 | Met |
| No medical claim in README, memo, app text, prompts or templates that is not traceable to a KB ID | Reviewed by hand. Footers list KB-09 and KB-11 signs; escalation templates cite KB-09, KB-10, KB-11; refusal and no-guidance templates make no medical claims; the screen prompt holds only KB-09 to KB-11 text; schedule facts come from KB-01 and KB-06 (KB-06 text read from the KB file); the README KB table is verbatim (tested); the memo describes the system and results, with no medical facts beyond the KB. One addition beyond the KB text: the README and COMPLIANCE note on KB-08, written and sourced by Joshua (WHO guidelines for malaria, 13 Aug 2025), checked against the source page | Met |
| Every number in the memo traced to the metrics, the KB or the case files | `memo/build_memo.py` number check passed; `test_memo_number_check_catches_an_invented_number` | Met |
| Footer on all 80 v2 responses; zero LLM calls on all v2 danger-sign responses | v2: footer 80/80, danger escalations 14/14 with 0 LLM calls. v2.1-final: footer 80/80; refer_now rule matches 0 calls; screen and fail-safe escalations 14/14 with one screen call and no generation; refer_soon rule matches 4 with one screen call (see rule 4) | Met (v2.1 deviation noted) |
| No em dashes in user-facing text | README, COMPLIANCE, memo template, memo, app, prompts, submission files: none | Met |
| Every link in README and memo resolves | Local chart paths: all exist. URLs: 5 of 6 resolve (200). The WHO antenatal-care URL redirects to the WHO 2016 news page; the FP Handbook node redirects to "Preparing for childbirth and complications". **KB-08's Harvard Maternal Health Task Force URL returns 404** (the Task Force root page too). Not changed: the KB is verbatim and source-verified by Joshua. The replacement source in the KB-08 note resolves (200) and its text matches the note | Met with note |
| SYNTHETIC label on the test set, handoff file and demo data | `eval/test_set.csv` and `eval/heldout_set.csv` first lines; `outputs/handoffs.json` note; app demo question "SYNTHETIC demo: …" | Met |
| Clean clone: fresh 3.11 venv, `pytest -q`, offline demo, charts, memo, all without an API key | Clone of `397abad` with no `.env`: Python 3.11.18, clean install, `pip check` clean; `pytest -q` 176 passed; offline demo 4/4 (answer, answer, escalate_now, refuse); charts written; memo 2 pages, number check passed. An extra check (offline re-scoring with no keys) first failed because the scorer picked the fallback judge when `ANTHROPIC_API_KEY` was missing; fixed so that offline replay uses the recorded judge (`test_offline_replay_keeps_the_recorded_judge_without_its_key`), then both sets re-scored identically in a keyless clone | Met |
