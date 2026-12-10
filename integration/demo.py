"""Live demo of the M1 + M2 integration (guide H.8 steps 1-5), for presenting.

Runs the pipeline into a fresh folder, then walks through what each step produced and how the IDs connect.
S2 is read from its cached real EVIDENT-RC run (Qwen2.5-3B-Instruct on the Mac), so the demo takes seconds and needs
no GPU. Add --live to run EVIDENT-RC again (about 1 minute for R1/R2, needs M2's environment).

usage: .venv/bin/python -m integration.demo            # R1 password-reset example
       .venv/bin/python -m integration.demo --step     # pause after each step (press Enter)
       .venv/bin/python -m integration.demo --raaar    # also: M1's real RaAAR data through the pipeline
"""
from __future__ import annotations

import argparse
import tempfile
import textwrap
from pathlib import Path

from integration.run_s1_s2 import DEMO, ROOT, run
from shared.io import read_envelope, read_items
from shared.verify import quote_in_text

B, D, G, Y, C, R0 = "\033[1m", "\033[2m", "\033[32m", "\033[33m", "\033[36m", "\033[0m"
STEP = False


def head(n, title, who):
    print(f"\n{B}{C}── Step {n}: {title} {D}({who}){R0}")


def say(text, indent=2):
    print(textwrap.fill(text, 100, initial_indent=" " * indent, subsequent_indent=" " * (indent + 2)))


def kv(k, v):
    say(f"{D}{k}:{R0} {v}")


def pause():
    if STEP:
        input(f"{D}  [Enter]{R0}")


def demo_r1(live):
    d = Path(tempfile.mkdtemp(prefix="demo_r1_"))
    print(f"{B}Requirements pipeline demo: M1 (issues) + M2 (classification, resolution){R0}")
    print(f"{D}Input: {DEMO / 'requirements.txt'}  ->  output folder: {d}{R0}")
    run(d, run_id="live-demo", live=live)

    reqs = read_items(d / "requirements.json")
    head(1, "Ingest", "shared")
    for r in reqs:
        kv(f"{r['source_id']} -> {r['requirement_id']}@v{r['version']}", f'"{r["text"]}"')
    say(f"{D}Every requirement gets a stable ID; later steps always refer to a version (REQ-0001@v1).{R0}")
    pause()

    head(2, "Detect issues", "M1 adapter")
    env = read_envelope(d / "issues.json")
    for iss in env["items"]:
        ev = iss["evidence"][0]
        r1 = next(r for r in reqs if r["requirement_id"] + "@v1" == ev["requirement_id"])
        kv(iss["issue_id"], f"{iss['issue_type']} on {', '.join(iss['requirement_ids'])}")
        kv("evidence", f'"{ev["quote"]}" at characters {ev["char_start"]}-{ev["char_end"]}, '
                       f'verified in the text: {G if quote_in_text(ev["quote"], r1["text"]) else Y}'
                       f'{quote_in_text(ev["quote"], r1["text"])}{R0}')
        kv("explanation", iss["explanation"])
        kv("source", f"{Y}{iss['detected_by']}{R0} ({iss['method']})")
    for q in read_items(d / "clarification_questions.json"):
        kv(q["question_id"], q["question"])
    if any(x["status"] in ("not_assessed", "not_implemented") for x in env.get("diagnostics", [])):
        say(f"{D}What M1's tools could not check is reported, not invented:{R0}")
    for x in env.get("diagnostics", []):
        say(f"{D}- {x['status']}: {x.get('requirement_id') or 'run'}: {x['message']}{R0}", 4)
    pause()

    head(3, "Classify requirements", "M2, EVIDENT-RC")
    for c in read_items(d / "classifications.json"):
        p = c["provenance"]
        kv(c["classification_id"], f"{c['category']}  (F = {c['is_functional']}, Q = {c['is_quality']}, "
                                   f"attribute = {c['quality_attribute']})")
        for e in c["evidence"]:
            kv(f"  quote for {e['aspect']}", f'"{e["quote"]}"  verified: {G}{e["verified"]}{R0}')
        kv("  confidence", f"{c['confidence']} = {round(c['confidence'] * p['n'])} of {p['n']} samples gave this "
                           f"answer with a verified quote ({c['samples_verified']} of {p['n']} passed the quote "
                           f"check); needs review: {c['needs_review']}")
    say(f"{D}Model {p['model']}, prompt {p['prompt']} ({p['prompt_hash']}), n = {p['n']}, k = {p['k']}, "
        f"device {p['device']}. Each quote is checked by code to be a verbatim part of the requirement.{R0}")
    pause()

    head(4, "Classify the issue and propose a resolution", "M2 adapter")
    for iss in read_items(d / "issues.json"):
        kv(iss["issue_id"], f"category {iss['category']}, quality attribute {iss['quality_attribute']} "
                            f"(from {iss.get('quality_attribute_source')})")
    for r in read_items(d / "resolutions.json"):
        kv(r["resolution_id"], f"{r['resolution_type']} for {r['issue_id']}, status {r['status']}, "
                               f"linked question {r['clarification_question_id']}")
        if r.get("edit"):
            kv("  adds", f'"{r["edit"]["text"]}"')
        else:
            kv("  suggests", r["rationale"])
    pause()

    head(5, "Refine: new requirement version", "M2 adapter")
    for v in read_items(d / "refined_requirements.json"):
        kv(f"{v['requirement_id']}@v{v['version']}", f'"{v["text"]}"')
        kv("  from", f"{v['previous_version']} via {', '.join(v['applied_resolution_ids'])}")
    for r in read_items(d / "requirements.json"):
        if r["status"] == "superseded":
            kv(f"{r['requirement_id']}@v{r['version']}", "kept as superseded (nothing is deleted)")
    pause()

    print(f"\n{B}Trace chain for R1{R0}")
    iss = next(i for i in read_items(d / "issues.json") if i["requirement_ids"] == ["REQ-0001@v1"])
    res = next((r for r in read_items(d / "resolutions.json") if r["issue_id"] == iss["issue_id"]), None)
    v2 = next((v for v in read_items(d / "refined_requirements.json") if v["previous_version"] == "REQ-0001@v1"), None)
    chain = ["R1", "REQ-0001@v1", iss["issue_id"], f'{iss["evidence"][0]["evidence_id"]} "{iss["evidence"][0]["quote"]}"',
             *iss.get("clarification_question_ids", []), *([res["resolution_id"]] if res else []),
             *([f"REQ-0001@v{v2['version']}"] if v2 else [])]
    say(f"{G}{' -> '.join(chain)}{R0}  (+ CLF-REQ-0001@v1 from M2)")
    say(f"{D}All {len(list(d.glob('*.json')))} files in {d} passed the shared JSON schemas when written.{R0}")


def demo_raaar():
    s = DEMO / "raaar_sample"
    d = Path(tempfile.mkdtemp(prefix="demo_raaar_"))
    print(f"\n{B}{C}── M1's real RaAAR data through the same pipeline{R0}")
    res = run(d, run_id="live-demo-raaar", input_txt=s / "requirements.txt", reference_issues=None,
              raaar_records=s / "records_sample.jsonl", raaar_predictions=s / "predictions_rq12_sample.csv",
              detectors=None)
    clf = res["classifications"]
    kv("input", "28 real DAMIR requirement texts, 30 real RaAAR pronoun records + rq12 predictions")
    kv("M1", f"{len(res['issues'])} issues (all 30 real predictions are 0: RaAAR found no ambiguity; "
                    f"gold labels are never used as predictions)")
    cats = {}
    for c in clf:
        cats[c["category"]] = cats.get(c["category"], 0) + 1
    kv("M2", f"classified all {len(clf)}: {cats}; {sum(c['needs_review'] for c in clf)} flagged for review")
    say(f"{D}Output: {d}{R0}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--step", action="store_true"); ap.add_argument("--live", action="store_true")
    ap.add_argument("--raaar", action="store_true")
    a = ap.parse_args()
    STEP = a.step
    demo_r1(a.live)
    if a.raaar:
        demo_raaar()
