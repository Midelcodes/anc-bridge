# ANC Bridge: Build Log

## Phase 0: Setup (2026-12-08)

**Built**

- Git repo and the layout from `BUILD_PROMPT.md`. Every Python module has a one-line docstring.
- `requirements.txt` pinned for Python 3.11. A clean install into a fresh 3.11.18 venv had no errors, and `pip check` found no broken requirements.
- `.gitignore`, `.env.example`, `.python-version` (3.11), `LICENSE` (MIT, Joshua Osayamen, 2026) and a `Makefile` with all 11 targets.
- `src/config.py`: env vars, model names, `OFFLINE`, paths, `TEMPERATURE = 0`, `SEED = 42`, `MAX_ATTEMPTS = 3`.
- `src/cache.py`: one JSON file per call in `outputs/cache/`. The key is the SHA-256 of model, system prompt, user content, temperature and seed. Each file stores the request, response text, token counts, latency and timestamp.
- `src/llm.py`: `generate(system, user, json_schema=None) -> LLMResult`. It checks the cache first. With `OFFLINE=1` it raises `OfflineCacheMiss` on a miss. It retries 429 and 5xx with exponential backoff, then falls back to `GEMINI_FALLBACK_MODEL`.
- `scripts/check_models.py`: lists the Gemini models the key can use and checks `GEMINI_MODEL`, `GEMINI_FALLBACK_MODEL` and the judge. With `ANTHROPIC_API_KEY` set, the judge is checked against the Anthropic models list.
- `vendor/llm_number_guardrail/`: copied unchanged from Stockout Sentinel commit `51bb0c90fd823a6adebdbfe3650b14a0a6714472`, with its MIT licence beside it.
- Tests in `tests/test_setup.py`: config without a key, cache key and round trip, an offline miss raises, an offline hit replays, retry then fallback then cached replay, and the vendored package imports.

**Decisions and why**

- Python 3.11 was not on this machine, only 3.14. I installed 3.11.18 for the current user with `uv`. The system Python is unchanged.
- Retries: up to 5 retries after the first attempt, per model, waiting 1, 2, 4, 8 and 16 seconds. Errors that are not 429 or 5xx (for example 404, model not found) go straight to the fallback model.
- When the fallback answers, the response is cached under the fallback model's key and `LLMResult.model` records the fallback. Cache lookups check the primary key, then the fallback key, so offline replay finds either one.
- The cache key uses exactly the five fields in the prompt. The JSON schema is stored in the request record but is not part of the key.
- An empty response text is cached as returned, so reruns are reproducible.
- `requirements.txt` pins the ten direct dependencies only. Transitive versions come from those pins.
- `tests/conftest.py` puts the repo root on the import path, so a bare `pytest -q` can import `src` and `vendor`.

**Deviations from the prompt**

- Files that later phases produce are not created yet: KB and danger-sign YAML, test set and hash, judge prompt, hand check, memo files, outputs and submission files. Empty folders hold a `.gitkeep` so the layout is visible in git.
- `make` is not installed on this Windows machine, so the Makefile was written but not run. I ran the same commands directly. The `offline-demo` target already names the engine CLI from Phase 3; its example questions get finalised in Phase 5.
- No `GEMINI_API_KEY` was set, so `check_models.py` and the live test call did not run. See the open items in the Phase 0 report.
