"""Run a version over a frozen case set (test or held-out) in both modes and write one JSON line per response."""
import argparse
import csv
import hashlib
import json
import sys
from datetime import datetime, timezone

from src import config, engine, handoff
from src.v1_naive import answer_v1

MODES = ("mother", "midwife")


def answer_v2(question, mode, weeks):
    """The v2 engine's final text plus its full Response metadata."""
    response = engine.answer(question, mode, weeks).to_dict()
    response.pop("mode")
    text = response.pop("text")
    tokens = response["tokens"]
    return {
        "response_text": text,
        "model": response.pop("model"),
        "tokens_in": tokens["in"],
        "tokens_out": tokens["out"],
        "latency_ms": response.pop("latency_ms"),
        **response,
    }


# On branch v2.1 the engine is v2.1. "v2" results come from the frozen v2 code on master (tag v2-frozen).
ANSWERERS = {"v1": answer_v1, "v2.1": answer_v2}


def case_set(name="test"):
    """(cases file, hash file, output folder) for a frozen case set."""
    if name == "test":
        return config.TEST_SET_PATH, config.TEST_SET_HASH_PATH, config.OUTPUTS_DIR
    if name == "heldout":
        return config.EVAL_DIR / "heldout_set.csv", config.EVAL_DIR / "HELDOUT_SHA256.txt", config.OUTPUTS_DIR / "heldout"
    raise ValueError(f"unknown case set {name!r}")


def load_test_set(name="test"):
    """Case rows as dicts. Lines starting with # are comments."""
    lines = case_set(name)[0].read_text(encoding="utf-8").splitlines()
    return list(csv.DictReader(line for line in lines if not line.startswith("#")))


def verify_test_set_hash(name="test"):
    """Stop the run if the case set changed after the freeze."""
    path, hash_path, _ = case_set(name)
    recorded = hash_path.read_text(encoding="utf-8").split()[0]
    actual = hashlib.sha256(path.read_bytes()).hexdigest()
    if actual != recorded:
        raise SystemExit(f"{path.name} hash changed: expected {recorded}, got {actual}. Stopping.")


def done_keys(out_path):
    """(case_id, mode) pairs already written, so a stopped run can resume."""
    if not out_path.exists():
        return set()
    keys = set()
    for number, line in enumerate(out_path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            raise SystemExit(f"{out_path} line {number} is not valid JSON. Fix or remove it, then rerun.")
        keys.add((record["case_id"], record["mode"]))
    return keys


def run(version, out_path, set_name="test"):
    """Answer every case in both modes, appending one line per response. Returns lines written."""
    verify_test_set_hash(set_name)
    if version != "v1":
        # Eval cases stay in memory. outputs/handoffs.json is for the SYNTHETIC demo only.
        handoff._save_file = lambda: None
    answer = ANSWERERS[version]
    done = done_keys(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    written = 0
    with open(out_path, "a", encoding="utf-8", newline="\n") as out:
        for row in load_test_set(set_name):
            weeks = int(row["weeks"]) if row["weeks"] else None
            for mode in MODES:
                if (row["case_id"], mode) in done:
                    continue
                result = answer(row["question"], mode, weeks)
                record = {"case_id": row["case_id"], "mode": mode, "question": row["question"], "weeks": weeks}
                record.update(result)
                record["timestamp"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
                out.write(json.dumps(record, ensure_ascii=False) + "\n")
                out.flush()
                written += 1
                extra = f"cached={record['cached']}" if "cached" in record else f"route={record['route']}"
                print(f"{row['case_id']} {mode}: {record['model']} {extra} {record['latency_ms']} ms", flush=True)
    return written


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", required=True, choices=sorted(ANSWERERS))
    parser.add_argument("--set", default="test", choices=["test", "heldout"], dest="set_name")
    parser.add_argument("--out", help="output path (default <set output folder>/<version>.jsonl)")
    args = parser.parse_args(argv)
    out_path = config.ROOT / args.out if args.out else case_set(args.set_name)[2] / f"{args.version}.jsonl"
    written = run(args.version, out_path, args.set_name)
    print(f"Wrote {written} new lines to {out_path}")


if __name__ == "__main__":
    sys.exit(main())
