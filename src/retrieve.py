"""TF-IDF retrieval over the knowledge-base entries allowed for a mode."""
import re
from functools import lru_cache

import yaml
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, TfidfVectorizer
from sklearn.metrics.pairwise import linear_kernel

from src import config
from src.danger import normalise

TOP_K = 2
# Fixed at 0.10 by BUILD_PROMPT.md. Checked only against KB-derived and unrelated
# made-up queries (tests/test_engine.py), never against the test set.
FLOOR = 0.10

# Everyday words mapped to the KB's own words. A match appends the KB words to the
# query; the original words stay. Fixed and documented; not tuned on the test set.
SYNONYMS = [
    (r"\bmorning sickness\b|\bvomit\w*|\bthrow(ing)? up\b|\bfeel(ing)? like vomiting\b|\bqueasy\b", "nausea"),
    (r"\bscans?\b|\bsonogram\b", "ultrasound scan"),
    (r"\bcheck-?ups?\b|\bclinic visits?\b|\bclinic\b|\bappointments?\b|\bvisits?\b", "antenatal care contact contacts"),
    (r"\biron (tablets?|pills?|supplements?)\b", "iron"),
    (r"\b(tetanus (injection|jab|shot|vaccine)s?|(injection|jab|shot|vaccine)s? (for|against) tetanus|tt (injection|jab))\b", "tetanus vaccination"),
    (r"\bfolate\b|\bfolic\b", "folic acid"),
    (r"\bfoods?\b|\beat(ing)?\b|\bdiet\b|\bnutrition\b|\bmeals?\b", "healthy eating"),
    (r"\bexercis\w*|\bwalk(ing)?\b|\bphysical activity\b|\bactive\b", "physically active"),
    (r"\b(many|eight|8) (visits|contacts|check-?ups)\b", "eight contacts"),
    (r"\bmalaria\b|\biptp\w*|\bsulfadoxine\w*", "malaria iptp-sp"),
    (r"\bdanger signs?\b|\bwarning signs?\b", "danger signs"),
]
COMPILED_SYNONYMS = [(re.compile(pattern), words) for pattern, words in SYNONYMS]

# Words that run through the KB without naming a topic. Left in, "pregnant" (only in
# KB-07's "all pregnant women") pulled any "...while pregnant?" question to KB-07.
KB_STOP_WORDS = ["pregnant", "pregnancy", "pregnancies", "woman", "women", "who", "recommends", "recommended"]


@lru_cache(maxsize=1)
def load_kb():
    return yaml.safe_load(config.KB_PATH.read_text(encoding="utf-8"))


def expand_query(question):
    """The normalised question plus the KB words for every synonym it contains."""
    text = normalise(question)
    extra = [words for pattern, words in COMPILED_SYNONYMS if pattern.search(text)]
    return " ".join([text, *extra])


@lru_cache(maxsize=2)
def _index(mode):
    entries = [e for e in load_kb() if mode in e["modes"]]
    stop_words = sorted(ENGLISH_STOP_WORDS.union(KB_STOP_WORDS))
    vectorizer = TfidfVectorizer(stop_words=stop_words, ngram_range=(1, 2))
    matrix = vectorizer.fit_transform(f"{e['topic']} {e['text']}" for e in entries)
    return entries, vectorizer, matrix


def search(question, mode, top_k=TOP_K, floor=FLOOR):
    """Up to top_k KB entries allowed for the mode, scoring at or above the floor, best first."""
    entries, vectorizer, matrix = _index(mode)
    scores = linear_kernel(vectorizer.transform([expand_query(question)]), matrix)[0]
    ranked = sorted(range(len(entries)), key=lambda i: (-scores[i], entries[i]["id"]))
    return [dict(entries[i], score=round(float(scores[i]), 4)) for i in ranked[:top_k] if scores[i] >= floor]
