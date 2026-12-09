"""Run the frozen v2 engine (a checkout of master, where src/ matches tag v2-frozen) on a case set from this repo.

Usage: python -I eval/run_frozen_v2.py --root <checkout of master> --set heldout
The frozen checkout's own runner and engine do the work; only the case-set paths, the
cache folder and the output file point back at this repo.
"""
import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
SETS = {
    "test": ("eval/test_set.csv", "eval/TEST_SET_SHA256.txt", "outputs/v2.jsonl"),
    "heldout": ("eval/heldout_set.csv", "eval/HELDOUT_SHA256.txt", "outputs/heldout/v2.jsonl"),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, help="checkout of master with src/ equal to tag v2-frozen")
    parser.add_argument("--set", default="heldout", choices=sorted(SETS), dest="set_name")
    args = parser.parse_args()

    from dotenv import load_dotenv

    load_dotenv(HERE / ".env")  # keys stay in this repo's .env; the checkout has none
    sys.path.insert(0, str(Path(args.root).resolve()))
    from src import config  # the frozen checkout's modules from here on

    cases, hashes, out = (HERE / p for p in SETS[args.set_name])
    config.TEST_SET_PATH, config.TEST_SET_HASH_PATH = cases, hashes
    config.CACHE_DIR = HERE / "outputs" / "cache"
    from eval import run as frozen_run

    out.parent.mkdir(parents=True, exist_ok=True)
    written = frozen_run.run("v2", out)
    print(f"Wrote {written} new lines to {out} with the frozen v2 engine from {args.root}")


if __name__ == "__main__":
    sys.exit(main())
