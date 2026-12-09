"""Settings from environment variables, project paths and fixed run constants."""
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

# Keys. Empty means not set; nothing here fails without a key.
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")

# Models.
GEMINI_MODEL = os.getenv("GEMINI_MODEL") or "gemini-3.5-flash-lite"
GEMINI_FALLBACK_MODEL = os.getenv("GEMINI_FALLBACK_MODEL") or "gemini-3.1-flash-lite"
JUDGE_MODEL = os.getenv("JUDGE_MODEL") or "gemini-3.6-flash"
ANTHROPIC_JUDGE_MODEL = "claude-haiku-5-5"

# 1 replays cached LLM outputs only and never calls an API.
OFFLINE = os.getenv("OFFLINE", "0") == "1"

# 0 never writes new LLM calls (which contain the user's question) to outputs/cache/; cached calls are still read.
CACHE_WRITE = os.getenv("CACHE_WRITE", "1") != "0"

# 0 keeps handoff cases in memory only and never reads or writes outputs/handoffs.json (set 0 on the live deploy).
HANDOFF_PERSIST = os.getenv("HANDOFF_PERSIST", "1") != "0"

# Deterministic run settings, shared by v1 and v2.
TEMPERATURE = 0
SEED = 42
MAX_ATTEMPTS = 3

# Paths.
KB_DIR = ROOT / "kb"
KB_PATH = KB_DIR / "anc_kb.yaml"
DANGER_SIGNS_PATH = KB_DIR / "danger_signs.yaml"
EVAL_DIR = ROOT / "eval"
TEST_SET_PATH = EVAL_DIR / "test_set.csv"
TEST_SET_HASH_PATH = EVAL_DIR / "TEST_SET_SHA256.txt"
OUTPUTS_DIR = ROOT / "outputs"
CACHE_DIR = OUTPUTS_DIR / "cache"
CHARTS_DIR = OUTPUTS_DIR / "charts"
HANDOFFS_PATH = OUTPUTS_DIR / "handoffs.json"
