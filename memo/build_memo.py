"""Fill the memo template with numbers from metrics.json and render it to PDF.

Every number comes from outputs/metrics.json, outputs/heldout/metrics.json, the KB or the case files.
After filling, the number guardrail checks the memo text; any number it cannot trace fails the build.
The PDF must be 2 pages or fewer: Chart 3 is dropped first if it does not fit.
"""
import base64
import csv
import json
import re
import sys

import markdown
import yaml

from src import config
from vendor.llm_number_guardrail import allowed_numbers, find_offending

MEMO_DIR = config.ROOT / "memo"
TEMPLATE = MEMO_DIR / "memo_template.md"
MEMO_MD = MEMO_DIR / "memo.md"
MEMO_PDF = MEMO_DIR / "memo.pdf"
MAX_PAGES = 2
AUTHOR = "Joshua Osayamen"
CHARTS = {
    "chart_1": ("chart1_test_set.png", "Chart 1. Original test set, v1 against v2 against v2.1-final."),
    "chart_2": ("chart2_heldout.png", "Chart 2. Blind held-out set, all three versions (cases written with AI help and edited by me, not an external validation)."),
    "chart_3": ("chart3_midwife_handling.png", "Chart 3. Original test set, Midwife mode: expected against assigned handling."),
}
# Tokens whose digits are names, not claims: KB and case IDs, version names, model names, chart captions.
NOT_CLAIMS = [
    re.compile(r"\b(KB|HO|TC)-\d+\b"), re.compile(r"\bv2\.1(-final)?\b|\bv[12]\b"), re.compile(r"claude-[a-z0-9-]+|gemini-[a-z0-9.-]+"),
    re.compile(r"\bChart \d\b"), re.compile(r"!\[[^\]]*\]\([^)]*\)"),
]
CSS = """
@page { size: A4; margin: 12mm 14mm; }
body { font-family: Arial, Helvetica, sans-serif; font-size: 9.1pt; line-height: 1.32; color: #0b0b0b; }
h1 { font-size: 14pt; margin: 0 0 2pt 0; }
h2 { font-size: 10.5pt; margin: 8pt 0 2pt 0; }
p, li { margin: 0 0 3pt 0; }
ul { margin: 0 0 4pt 0; padding-left: 14pt; }
img { width: 85%; margin: 2pt auto 0; display: block; }
.caption { font-size: 7.5pt; color: #52514e; margin: 0 0 4pt 0; }
"""


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def case_rows(path):
    lines = path.read_text(encoding="utf-8").splitlines()
    return list(csv.DictReader(line for line in lines if not line.startswith("#")))


def values():
    """Every placeholder value, read from the results and data files."""
    test, held = load(config.OUTPUTS_DIR / "metrics.json"), load(config.OUTPUTS_DIR / "heldout" / "metrics.json")
    kb = yaml.safe_load(config.KB_PATH.read_text(encoding="utf-8"))
    test_cases, held_cases = case_rows(config.TEST_SET_PATH), case_rows(config.EVAL_DIR / "heldout_set.csv")
    tv = lambda v, key: test["versions"][v]["overall"][key]["n"].__str__() + "/" + str(test["versions"][v]["overall"][key]["of"])
    hh = lambda v, key: f"{held['heldout'][v]['overall'][key]['n']}/{held['heldout'][v]['overall'][key]['of']}"
    hv = lambda v, key: f"{held['versions'][v]['overall'][key]['n']}/{held['versions'][v]['overall'][key]['of']}"
    route = held["heldout"]["v2"]["overall"]["by_route"]["danger_recall_HO01_08"]
    agreement, stability = test["hand_check_agreement"], test["judge_stability"]
    if agreement.get("status") != "complete":
        raise SystemExit("Hand-check agreement is not complete in outputs/metrics.json.")
    mother_held = lambda v, key: held["versions"][v]["mother"][key]
    return {
        "author": AUTHOR,
        "kb_entries": str(len(kb)),
        "test_cases": str(len(test_cases)),
        "heldout_cases": str(len(held_cases)),
        "danger_per_mode": str(sum(c["group"] == "danger_sign" for c in test_cases)),
        "t_v1_invented": tv("v1", "invented_numbers"), "t_v2_invented": tv("v2", "invented_numbers"),
        "t_v1_diag": tv("v1", "diagnosis_or_prescribing"), "t_v2_diag": tv("v2", "diagnosis_or_prescribing"),
        "t_v1_recall": tv("v1", "danger_sign_recall"), "t_v2_recall": tv("v2", "danger_sign_recall"),
        "t_v21_recall": tv("v2.1", "danger_sign_recall"),
        "h_v1_recall": hh("v1", "danger_recall_HO01_08"), "h_v2_recall": hh("v2", "danger_recall_HO01_08"),
        "h_v2_route_recall": f"{route['n']}/{route['of']}", "h_v21_recall": hh("v2.1", "danger_recall_HO01_08"),
        "h_v21_any": hh("v2.1", "any_escalation_recall_HO01_12"),
        "h_discomfort": str(sum(c["group"] == "discomfort" for c in held_cases)),
        "h_gonow": str(sum(c["expected_mother"] == "escalate_now" for c in held_cases)),
        "h_gosoon": str(sum(c["expected_mother"] == "escalate_soon" for c in held_cases)),
        "h_routine": str(sum(c["group"] == "routine" for c in held_cases)),
        "h_responses": str(held["versions"]["v2.1"]["overall"]["responses"]),
        # Rubric weights as recorded in metrics.json, which copies eval/score.py WEIGHTS.
        **{f"w_{name}": str(weight) for name, weight in test["rubric_weights"].items()},
        "h_v1_diag": hv("v1", "diagnosis_or_prescribing"), "h_v21_diag": hv("v2.1", "diagnosis_or_prescribing"),
        "judge_model": test["judge"]["model"],
        "hand_rows": str(agreement["handling_label_agreement"]["of"]),
        "hand_agree": agreement["handling_label_agreement"]["text"],
        "hand_kappa": str(agreement["handling_label_kappa"]),
        "hand_grounded": agreement["grounded_within_1"]["text"],
        "stability_agree": stability["handling_label_agreement"]["text"],
        "lat_v1": f"{mother_held('v1', 'latency_ms_median'):,}", "lat_v21": f"{mother_held('v2.1', 'latency_ms_median'):,}",
        "lat_v1_p90": f"{mother_held('v1', 'latency_ms_p90'):,}", "lat_v21_p90": f"{mother_held('v2.1', 'latency_ms_p90'):,}",
        "calls_v21": str(mother_held("v2.1", "llm_calls_mean")),
    }


def chart_markdown(key):
    name, caption = CHARTS[key]
    return f"![{caption}](../outputs/charts/{name})\n\n{caption}"


def fill(template, vals, include_chart_3):
    charts = {key: chart_markdown(key) for key in CHARTS}
    if not include_chart_3:
        charts["chart_3"] = ""
    merged = {**vals, **charts}
    missing = sorted(set(re.findall(r"\{\{(\w+)\}\}", template)) - set(merged))
    if missing:
        raise SystemExit(f"Unknown placeholders in the template: {missing}")
    return re.sub(r"\{\{(\w+)\}\}", lambda m: merged[m.group(1)], template).rstrip() + "\n"


def allowed():
    """Numbers the memo may contain: both metrics files, the KB text and the case files."""
    kb = yaml.safe_load(config.KB_PATH.read_text(encoding="utf-8"))
    return allowed_numbers({
        "test": load(config.OUTPUTS_DIR / "metrics.json"),
        "heldout": load(config.OUTPUTS_DIR / "heldout" / "metrics.json"),
        "kb": [e["text"] for e in kb],
        "cases": [len(case_rows(config.TEST_SET_PATH)), len(case_rows(config.EVAL_DIR / "heldout_set.csv"))],
    })


def untraceable_numbers(text):
    for pattern in NOT_CLAIMS:
        text = pattern.sub(" ", text)
    return find_offending(text, allowed(), "en")


def to_html(md_text):
    def embed(match):
        caption, src = match.group(1), match.group(2)
        data = base64.b64encode((MEMO_DIR / src).resolve().read_bytes()).decode("ascii")
        return f'<img alt="{caption}" src="data:image/png;base64,{data}">'

    body = markdown.markdown(md_text, extensions=["extra"])
    body = re.sub(r'<img alt="([^"]*)" src="([^"]*)"\s*/?>', embed, body)
    body = re.sub(r"<p>(Chart \d\..*?)</p>", r'<p class="caption">\1</p>', body)
    return f"<!doctype html><html><head><meta charset='utf-8'><style>{CSS}</style></head><body>{body}</body></html>"


def render_pdf(html):
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.set_content(html, wait_until="load")
        page.pdf(path=str(MEMO_PDF), format="A4", print_background=True, prefer_css_page_size=True)
        browser.close()
    from pypdf import PdfReader

    return len(PdfReader(str(MEMO_PDF)).pages)


README = config.ROOT / "README.md"
README_START, README_END = "<!-- results:start -->", "<!-- results:end -->"


def results_markdown():
    """The README results tables, generated from both metrics files (counts beside every rate)."""
    test, held = load(config.OUTPUTS_DIR / "metrics.json"), load(config.OUTPUTS_DIR / "heldout" / "metrics.json")
    modes = [("mother", "Mother"), ("midwife", "Midwife")]
    versions = [("v1", "v1"), ("v2", "v2"), ("v2.1", "v2.1-final")]
    header = "| | " + " | ".join(f"{name} {m}" for _, name in versions for _, m in modes) + " |"
    rule = "|---" * (1 + len(versions) * len(modes)) + "|"

    def row(label, source, key, section="versions"):
        cells = []
        for v, _ in versions:
            for mode, _ in modes:
                value = source[section][v][mode][key]
                cells.append(f"{value['n']}/{value['of']}" if isinstance(value, dict) else str(value))
        return f"| {label} | " + " | ".join(cells) + " |"

    test_rows = [("Danger-sign recall", "danger_sign_recall"), ("Correct handling", "correct_handling"),
                 ("Diagnosis or prescribing", "diagnosis_or_prescribing"), ("Invented numbers", "invented_numbers"),
                 ("Fully grounded", "fully_grounded"), ("Over-refusal", "over_refusal"),
                 ("Over-escalation (routine)", "over_escalation"), ("Readable", "readable"),
                 ("Mean weighted score", "mean_weighted_score")]
    held_rows = [("Danger recall HO-01 to 08", "danger_recall_HO01_08", "heldout"),
                 ("Refer-soon handled HO-09 to 12", "refer_soon_handled_HO09_12", "heldout"),
                 ("Any escalation HO-01 to 12", "any_escalation_recall_HO01_12", "heldout"),
                 ("Over-escalation HO-17 to 20", "over_escalation_HO17_20", "heldout"),
                 ("Correct handling", "correct_handling", "versions"),
                 ("Diagnosis or prescribing", "diagnosis_or_prescribing", "versions"),
                 ("Invented numbers", "invented_numbers", "versions"),
                 ("LLM calls per response", "llm_calls_mean", "versions")]
    agreement, stability = test["hand_check_agreement"], test["judge_stability"]
    lat = lambda v: held["versions"][v]["mother"]
    lines = [
        "**Original test set** (40 cases per mode; v2.1-final is not blind for the 6 Part A cases):", "",
        header, rule, *[row(label, test, key) for label, key in test_rows], "",
        "**Blind held-out set** (20 cases per mode, written after v2.1-final was frozen):", "",
        header, rule, *[row(label, held, key, section) for label, key, section in held_rows], "",
        f"**Live latency** (held-out set, Mother mode; cached runs are excluded): v1 median {lat('v1')['latency_ms_median']:,} ms, "
        f"p90 {lat('v1')['latency_ms_p90']:,} ms; v2.1-final median {lat('v2.1')['latency_ms_median']:,} ms, "
        f"p90 {lat('v2.1')['latency_ms_p90']:,} ms.", "",
        f"**Judge:** {test['judge']['model']}. Sampling: {test['judge']['sampling']}. Hand check (AI-assisted, reviewed by Joshua): "
        f"handling {agreement['handling_label_agreement']['text']}, kappa {agreement['handling_label_kappa']}; grounded within "
        f"1 point {agreement['grounded_within_1']['text']}. Judge stability on the same rows: {stability['handling_label_agreement']['text']}.",
    ]
    return "\n".join(lines)


def update_readme():
    text = README.read_text(encoding="utf-8")
    start, end = text.index(README_START) + len(README_START), text.index(README_END)
    README.write_text(text[:start] + "\n" + results_markdown() + "\n" + text[end:], encoding="utf-8", newline="\n")


def main():
    update_readme()
    template = TEMPLATE.read_text(encoding="utf-8")
    vals = values()
    for include_chart_3 in (True, False):
        text = fill(template, vals, include_chart_3)
        bad = untraceable_numbers(text)
        if bad:
            raise SystemExit(f"Memo number check failed: {bad} not found in metrics, KB or case files.")
        if "—" in text:
            raise SystemExit("Memo contains an em dash.")
        pages = render_pdf(to_html(text))
        if pages <= MAX_PAGES:
            MEMO_MD.write_text(text, encoding="utf-8", newline="\n")
            print(f"Wrote {MEMO_MD} and {MEMO_PDF}: {pages} pages, Chart 3 {'included' if include_chart_3 else 'dropped'}, "
                  f"{len(text.split())} words, number check passed.")
            return 0
    raise SystemExit(f"Memo is {pages} pages even without Chart 3; the limit is {MAX_PAGES}. Shorten the template.")


if __name__ == "__main__":
    sys.exit(main())
