"""Disk cache of every LLM call, one JSON file per call, so runs can replay offline."""
import hashlib
import json
from datetime import datetime, timezone

from src import config


def make_key(model, system, user, temperature, seed):
    """SHA-256 of the fields that decide a response."""
    payload = json.dumps(
        {"model": model, "system": system, "user": user, "temperature": temperature, "seed": seed},
        sort_keys=True,
        ensure_ascii=False,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _path(key, cache_dir=None):
    return (cache_dir or config.CACHE_DIR) / f"{key}.json"


def get(key, cache_dir=None):
    """The stored record for this key, or None."""
    path = _path(key, cache_dir)
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def put(key, request, response_text, tokens_in, tokens_out, latency_ms, cache_dir=None):
    """Store one call. Writes to a temp file first so a crash never leaves half a record."""
    record = {
        "key": key,
        "request": request,
        "response_text": response_text,
        "tokens_in": tokens_in,
        "tokens_out": tokens_out,
        "latency_ms": latency_ms,
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    path = _path(key, cache_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(record, indent=2, ensure_ascii=False), encoding="utf-8", newline="\n")
    tmp.replace(path)
    return record
