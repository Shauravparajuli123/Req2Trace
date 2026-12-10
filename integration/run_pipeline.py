"""The whole team pipeline in one command (guide H.8 steps 1-9 + report):

  1 ingest -> 2 S1 issues -> 3-5 S2 classify, resolve, refine -> 6 S4 use cases, class diagram, code
  -> 7 trace links + S3 inferred links and coverage -> 8 requirement change + S3 impact -> 9 report + zip

usage:
  .venv/bin/python -m integration.run_pipeline --run-id demo-full \\
      [--input data/demo/requirements.txt] \\
      [--change REQ-0001 "The system shall allow users to reset their password using MFA."] \\
      [--s2-live] [--no-reference] [--no-zip]

M2 (EVIDENT-RC) is read from cache/ when the same requirements were classified before; with --s2-live it runs
in M2's own environment (EVIDENT_RC_DIR, EVIDENT_RC_PYTHON). If neither is possible the pipeline continues
without classifications (guide B.4: S2 is a soft dependency) and says so in the diagnostics.
M4 (req2code) needs an LLM: Ollama with qwen2.5:7b-instruct (OLLAMA_HOST), or a cached S4 run in cache/s4_*.
M3 (DoCIT) runs on CPU (scikit-learn, javalang).
Everything is written to runs/<run_id>/; results/<run_id>.zip holds the whole folder.
"""
from __future__ import annotations

import argparse
import json
import shutil
from contextlib import contextmanager
from pathlib import Path

from integration import report, run_s1_s2, run_s3_s4
from integration.adapters import s2_adapter
from shared.io import read_items, write_items

ROOT = Path(__file__).resolve().parents[1]


@contextmanager
def _without_s2_classifier():
    """Steps 1-5 with S2's classifier replaced by 'no classification' (resolutions and refinement still use
    M2's template code, which needs no model)."""
    orig = s2_adapter.classify_requirements
    s2_adapter.classify_requirements = lambda reqs, **kw: []
    try:
        yield
    finally:
        s2_adapter.classify_requirements = orig


def run(run_dir: Path, *, run_id: str, input_txt: str | Path, change=None, s2_live=False, reference=True) -> dict:
    run_dir = Path(run_dir)
    ref = run_s1_s2.DEMO / "reference_issues.json" if reference else None
    print("[1-5] ingest, M1 issues, M2 classification/resolution/refinement", flush=True)
    s2_note = None
    try:
        run_s1_s2.run(run_dir, run_id=run_id, input_txt=input_txt, reference_issues=ref, live=s2_live)
    except s2_adapter.CacheMiss as e:
        shutil.rmtree(run_dir); run_dir.mkdir(parents=True)
        s2_note = (f"M2 classification skipped: {e}. Use --s2-live with M2's environment to "
                   "classify these requirements.")
        print("      " + s2_note, flush=True)
        with _without_s2_classifier():
            run_s1_s2.run(run_dir, run_id=run_id, input_txt=input_txt, reference_issues=ref, live=False)
        env = json.loads((run_dir / "classifications.json").read_text())
        write_items(run_dir, "classifications", env["items"], run_id=run_id, generated_by="S2",
                    diagnostics=[{"component": "S2", "requirement_id": None, "status": "not_assessed",
                                  "message": s2_note}])
    print("[6-8] M4 design + code, trace links, M3 coverage" + (" and change impact" if change else ""),
          flush=True)
    out = run_s3_s4.run(run_dir, run_id=run_id, change=change)
    print("[9]   report", flush=True)
    md, html = report.write(run_dir)
    return {**out, "report": md, "html": html, "s2_note": s2_note}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--input", default=str(run_s1_s2.DEMO / "requirements.txt"),
                    help='text file, one requirement per line: "R1: The system shall ..."')
    ap.add_argument("--change", nargs=2, metavar=("REQUIREMENT_ID", "NEW_TEXT"))
    ap.add_argument("--s2-live", action="store_true", help="run M2's EVIDENT-RC if no cached run matches")
    ap.add_argument("--no-reference", action="store_true", help="do not add the manual R1 reference issue")
    ap.add_argument("--no-zip", action="store_true")
    a = ap.parse_args()
    out = ROOT / "runs" / a.run_id
    if out.exists():
        raise SystemExit(f"{out} already exists; IDs are never reused, so pick a new --run-id")
    out.mkdir(parents=True)
    res = run(out, run_id=a.run_id, input_txt=a.input, change=tuple(a.change) if a.change else None,
              s2_live=a.s2_live, reference=not a.no_reference)
    cov = read_items(out / "coverage_report.json")[0]
    print(f"\nrequirements covered: {cov['requirements_covered']}/{cov['requirements_total']}; "
          f"unsupported artifacts: {len(cov['unsupported_artifacts'])}; "
          f"inferred (S3) links: {cov.get('extensions', {}).get('inferred_links')}")
    if res["impact"]:
        print(f"change {res['impact']['change_id']}: {len(res['impact']['impacted'])} artifacts impacted")
    print(f"report: {res['report']}\n        {res['html']}")
    if not a.no_zip:
        (ROOT / "results").mkdir(exist_ok=True)
        z = shutil.make_archive(str(ROOT / "results" / a.run_id), "zip", out.parent, a.run_id)
        print(f"zip:    {z}")


if __name__ == "__main__":
    main()
