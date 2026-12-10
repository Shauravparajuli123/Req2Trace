"""Pipeline steps 1-5 of guide H.8 (ingest -> S1 -> S2 classify -> S2 resolve -> refine), writing every shared
file to runs/<run_id>/. Steps 6-9 (S4, S3, change) are not connected yet.

usage: .venv/bin/python -m integration.run_s1_s2 [--run-id demo] [--live] [--model Qwen/Qwen2.5-3B-Instruct]
       [--input REQS.txt] [--raaar-records X.jsonl --raaar-predictions Y.csv] [--no-reference]
By default S2 reads its cached run from cache/ (no GPU needed); --live runs EVIDENT-RC if no cache matches.
Real RaAAR demo: --run-id raaar --input data/demo/raaar_sample/requirements.txt --no-reference
  --raaar-records data/demo/raaar_sample/records_sample.jsonl --raaar-predictions data/demo/raaar_sample/predictions_rq12_sample.csv
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from integration.adapters import s1_adapter, s1_detectors, s2_adapter
from shared.ids import IdIssuer
from shared.ingest import ingest
from shared.io import write_items

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "data" / "demo"


def run(run_dir: str | Path, *, run_id: str = "demo", input_txt: str | Path = DEMO / "requirements.txt",
        reference_issues: str | Path | None = DEMO / "reference_issues.json",
        raaar_records: str | Path | None = None, raaar_predictions: str | Path | None = None,
        detectors=s1_detectors,
        model: str = "Qwen/Qwen2.5-3B-Instruct", cache_dir: str | Path = ROOT / "cache", live: bool = False) -> dict:
    run_dir = Path(run_dir)
    issuer = IdIssuer(run_dir / "id_counters.json")
    w = lambda kind, items, by, diag=None: write_items(run_dir, kind, items, run_id=run_id, generated_by=by,
                                                       diagnostics=diag)
    # 1 ingest
    reqs, id_map = ingest(input_txt, issuer)
    (run_dir / "id_map.json").write_text(json.dumps(id_map, indent=1))
    w("requirements", reqs, "ingest")
    # 2 S1
    # M1's detectors, once filled in, replace the hand-written reference issue (detectors=None: not used)
    found = None
    if detectors is not None:
        try:
            found = detectors.detect([{**r, "ref": f"{r['requirement_id']}@v{r['version']}"} for r in reqs])
        except NotImplementedError:
            found = None
    fixtures = (json.loads(Path(reference_issues).read_text())["issues"]
                if reference_issues and found is None else None)
    recs, preds = s1_adapter.load_raaar(raaar_records, raaar_predictions) if raaar_records else (None, None)
    s1 = s1_adapter.detect_issues(reqs, issuer=issuer, raaar_records=recs, raaar_predictions=preds,
                                  reference_issues=fixtures, detector_issues=found,
                                  detector_covers=getattr(detectors, "COVERS", None) if found is not None else None)
    w("issues", s1["issues"], "S1", s1["diagnostics"])
    w("clarification_questions", s1["clarification_questions"], "S1")
    # 3 S2 classify
    clf = s2_adapter.classify_requirements(reqs, model=model, cache_dir=str(cache_dir), issuer=issuer, live=live)
    w("classifications", clf, "S2")
    # 4 S2 classify issues + resolve
    issues = s2_adapter.classify_issues(s1["issues"], clf)
    w("issues", issues, "S1+S2", s1["diagnostics"])
    res = s2_adapter.propose_resolutions(issues, reqs, clarification_questions=s1["clarification_questions"],
                                         issuer=issuer)
    w("resolutions", res, "S2")
    # 5 refine (new version; old version kept as superseded)
    refined = s2_adapter.refine_requirements(reqs, res)
    w("refined_requirements", refined, "S2")
    reqs_after = s2_adapter.supersede(reqs, refined)
    w("requirements", reqs_after, "ingest+S2")
    return {"requirements": reqs_after, "id_map": id_map, "issues": issues,
            "clarification_questions": s1["clarification_questions"], "diagnostics": s1["diagnostics"],
            "classifications": clf, "resolutions": res, "refined_requirements": refined}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-id", default="demo"); ap.add_argument("--live", action="store_true")
    ap.add_argument("--model", default="Qwen/Qwen2.5-3B-Instruct")
    ap.add_argument("--input", default=str(DEMO / "requirements.txt"))
    ap.add_argument("--raaar-records"); ap.add_argument("--raaar-predictions")
    ap.add_argument("--no-reference", action="store_true", help="do not add the manual R1 reference issue")
    ap.add_argument("--no-detectors", action="store_true", help="do not run M1's detectors")
    a = ap.parse_args()
    out = ROOT / "runs" / a.run_id
    if (out / "id_counters.json").exists():
        raise SystemExit(f"{out} already exists; IDs are never reused, so pick a new --run-id")
    run(out, run_id=a.run_id, input_txt=a.input, reference_issues=None if a.no_reference else DEMO / "reference_issues.json",
        raaar_records=a.raaar_records, raaar_predictions=a.raaar_predictions, model=a.model, live=a.live,
        detectors=None if a.no_detectors else s1_detectors)
    print("wrote", out)
