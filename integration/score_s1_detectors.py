"""Score M1's detectors on the labelled test set (data/s1_testset/).

usage: .venv/bin/python -m integration.score_s1_detectors [--out DIR] [--m1-only]

Runs integration/adapters/s1_detectors.detect on the 16 test requirements, converts the output with the S1 adapter
(quotes checked), and compares it with the 11 hand-labelled issues. A found issue matches an expected one when its
issue_type is in the expected accept_types, it names exactly the expected requirements, and one of its quotes shares
a word with the expected key_phrase. Prints one line per expected issue, the extra issues, and recall per type.
--m1-only scores M1's own code alone (without the additional rules in integration/issue_rules.py).
--out writes the converted issues.json and clarification_questions.json (schema-checked) to DIR.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from integration.adapters import s1_detectors
from integration.adapters.s1_adapter import convert_detector_issues
from shared.ids import IdIssuer, versioned
from shared.ingest import read_requirements_txt
from shared.ids import assign_requirement_ids
from shared.io import write_items

ROOT = Path(__file__).resolve().parents[1]
TESTSET = ROOT / "data" / "s1_testset"
STOP = {"the", "a", "an", "shall", "be", "to", "of", "and", "or", "system", "able", "with", "in", "on", "for", "by"}


def load_testset(path: Path = TESTSET):
    raw = read_requirements_txt(path / "requirements.txt")
    reqs, _ = assign_requirement_ids(raw, IdIssuer(), source_document="s1_testset")
    for r in reqs:
        r["ref"] = versioned(r["requirement_id"], r["version"])
    expected = json.loads((path / "expected_issues.json").read_text(encoding="utf-8"))["issues"]
    return reqs, expected


def _words(s: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", s.lower()) if w not in STOP}


def score(issues: list[dict], reqs: list[dict], expected: list[dict]) -> dict:
    src = {r["ref"]: r["source_id"] for r in reqs}
    used, rows = set(), []
    for e in expected:
        hit = None
        for i in issues:
            if i["issue_id"] in used or i["issue_type"] not in e["accept_types"]:
                continue
            if sorted(src[x] for x in i["requirement_ids"]) != sorted(e["requirements"]):
                continue
            if any(_words(ev["quote"]) & _words(e["key_phrase"]) for ev in i["evidence"]):
                hit = i; used.add(i["issue_id"]); break
        rows.append({"expected": e["id"], "requirements": e["requirements"], "accept_types": e["accept_types"],
                     "found": hit["issue_id"] if hit else None, "found_type": hit["issue_type"] if hit else None})
    extras = [{"issue_id": i["issue_id"], "issue_type": i["issue_type"],
               "requirements": [src[x] for x in i["requirement_ids"]], "quotes": [ev["quote"] for ev in i["evidence"]]}
              for i in issues if i["issue_id"] not in used]
    by_type: dict[str, list[int]] = {}
    for row in rows:
        key = "/".join(sorted(row["accept_types"]))
        by_type.setdefault(key, [0, 0])
        by_type[key][1] += 1
        by_type[key][0] += row["found"] is not None
    found = sum(r["found"] is not None for r in rows)
    return {"rows": rows, "extras": extras, "by_type": by_type, "recall": round(found / len(rows), 3),
            "found": found, "expected": len(rows)}


def run_detectors(detect=None):
    reqs, expected = load_testset()
    raw = (detect or s1_detectors.detect)(reqs)
    issuer = IdIssuer()
    issues, questions, diags = convert_detector_issues(raw, reqs, issuer=issuer)
    return reqs, expected, issues, questions, diags, score(issues, reqs, expected)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out")
    ap.add_argument("--m1-only", action="store_true", help="score M1's code without additional rules")
    a = ap.parse_args()
    detect = None
    if a.m1_only:
        def detect(reqs):
            return s1_detectors.detect(reqs, integration_rules=False)
    try:
        reqs, expected, issues, questions, diags, s = run_detectors(detect)
    except NotImplementedError as e:
        raise SystemExit(f"stopped: {e}")
    print(f"{'expected':9} {'requirements':14} {'accepted type':32} result")
    for r in s["rows"]:
        res = f"found {r['found']} ({r['found_type']})" if r["found"] else "MISSED"
        print(f"{r['expected']:9} {','.join(r['requirements']):14} {'/'.join(r['accept_types']):32} {res}")
    print(f"\nrecall: {s['found']} of {s['expected']} = {s['recall']}")
    for k, (f, n) in s["by_type"].items():
        print(f"  {k:32} {f} of {n}")
    print(f"\nextra issues (not in the labels; check whether they are real or false alarms): {len(s['extras'])}")
    for x in s["extras"]:
        print(f"  {x['issue_id']} {x['issue_type']:20} {','.join(x['requirements']):10} {x['quotes']}")
    if diags:
        print(f"\ndropped issues: {len(diags)}")
        for d in diags:
            print("  " + d["message"])
    if a.out:
        write_items(a.out, "issues", issues, run_id="s1-score", generated_by="S1", diagnostics=diags)
        write_items(a.out, "clarification_questions", questions, run_id="s1-score", generated_by="S1")
        (Path(a.out) / "score.json").write_text(json.dumps(s, indent=1))
        print(f"\nwrote {a.out}/")


if __name__ == "__main__":
    main()
