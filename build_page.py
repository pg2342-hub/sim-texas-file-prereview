"""Build docs/index.html (the GitHub Pages demo) from the eval set and the recorded reports.

    python3 docs/build_page.py

Reads data/cases.json, reports/*_results.json and reports/sim_api_responses.json. The ablation grid
is recomputed with the local agent (Node 18+), which runs the Function block code from the exported
workflow; it makes no network or model calls.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from run_eval import evaluate  # noqa: E402

CHECKS = [
    ("wrong_file", "Document from another file"),
    ("tax_match", "Address, year built, owner vs tax record"),
    ("iabs", "IABS notice"),
    ("signatures", "Contract signed by every party"),
    ("financing", "Third Party Financing Addendum"),
    ("hoa", "HOA addendum"),
    ("lead_paint", "Lead-based paint addendum"),
    ("seller_disclosure", "Seller's Disclosure Notice"),
    ("authority", "Entity signing authority"),
    ("earnest_money", "Earnest money within 3 days"),
    ("termination", "Release of earnest money"),
    ("closing", "Closing statement matches"),
]

# Two case notes cite the brokerage whose public guide the rules came from; the page keeps it generic.
SCRUB = [("Most common Texas return reason in Side's own guide.",
          "One of the most common Texas return reasons in a public brokerage compliance guide."),
         ("Side's guide lists", "A public brokerage compliance guide lists")]


def load(name):
    return json.loads((ROOT / "reports" / name).read_text())


def scrub(s):
    for a, b in SCRUB:
        s = s.replace(a, b)
    return s


cases = json.loads((ROOT / "data" / "cases.json").read_text())
responses = {r["case"]: r for r in load("sim_api_responses.json")}

ablation = []
for key, label in CHECKS:
    rows = evaluate("local", cases, 1, transform=lambda f, k=key: {**f, "test_options": {"disabled_checks": [k]}})
    ablation.append({"key": key, "label": label,
                     "failed": [r["id"] for r in rows if not r["pass"]],
                     "critical": [r["id"] for r in rows if r["critical"]]})

payload = {
    "cases": [{"id": c["id"], "tier": c["tier"], "title": c["title"], "why": scrub(c["why"]),
               "expected": c["expected"], "file": c["file"],
               "sim": responses[c["id"]]["response"], "sent_at": responses[c["id"]]["sent_at"]} for c in cases],
    "agents": {k: load(f"{k}_results.json") for k in ("sim", "local", "checklist_only")},
    "ablation": ablation,
}

template = (ROOT / "docs" / "template.html").read_text()
out = template.replace("/*DATA*/null", json.dumps(payload))
if re.search(r"\bSide\b", out) or re.search("[–—]", out):
    sys.exit("page text names the brokerage or has an en/em dash; fix the source text")
(ROOT / "docs" / "index.html").write_text(out)
print("wrote docs/index.html", len(out), "bytes")
