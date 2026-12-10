"""Pipeline steps 6-9 of guide H.8: S4 artifacts -> trace links + S3 coverage -> requirement change + S3 impact.

Starts from a finished steps 1-5 run (integration/run_s1_s2.py), copied into a new run folder so the original
stays unchanged.

usage: .venv/bin/python -m integration.run_s3_s4 --from-run runs/s1s2-2026-12-05 --run-id demo-s3s4 \
           [--change REQ-0001 "The system shall allow users to reset their password using MFA."]
"""
from __future__ import annotations

import argparse
import shutil
from pathlib import Path

from integration.adapters import s3_adapter, s4_adapter
from shared import links as L
from shared.change import apply_change
from shared.ids import IdIssuer
from shared.io import write_items
from shared.state import active_versions, all_versions, artifacts, load

ROOT = Path(__file__).resolve().parents[1]


def step6_s4(run_dir, issuer, run_id, s4=s4_adapter):
    out = s4.generate_artifacts(active_versions(run_dir), load(run_dir, "classifications"),
                                out_dir=Path(run_dir) / "artifacts", issuer=issuer)
    diag = out.get("diagnostics") or None
    for kind in ("use_cases", "class_diagram", "code_skeletons", "artifact_evaluation"):
        if out.get(kind):
            write_items(run_dir, kind, out[kind], run_id=run_id, generated_by="S4", diagnostics=diag)
    return out


def step7_links_s3(run_dir, issuer, run_id, s3=s3_adapter):
    links = L.update_links(run_dir, issuer, run_id=run_id)
    reqs, arts = active_versions(run_dir), artifacts(run_dir)
    inferred = s3.build_trace_links(reqs, arts, links, issuer=issuer)
    links = L.add_links(run_dir, inferred, run_id=run_id, generated_by="S3")
    cov = s3.coverage(reqs, arts, links)
    write_items(run_dir, "coverage_report", [cov], run_id=run_id, generated_by="S3")
    return cov


def step8_change(run_dir, issuer, run_id, requirement_id, new_text, s3=s3_adapter):
    res = apply_change(run_dir, requirement_id, new_text, issuer=issuer, run_id=run_id)
    L.update_links(run_dir, issuer, run_id=run_id)  # adds the refined_to link old version -> new version
    change = {**res["change"], "links_marked_suspect": res["links_marked_suspect"]}
    impact = s3.change_impact(change, load(run_dir, "trace_links"), artifacts(run_dir), all_versions(run_dir))
    write_items(run_dir, "change_impact", load(run_dir, "change_impact") + [impact], run_id=run_id,
                generated_by="S3")
    return res, impact


def run(run_dir, *, run_id, change: tuple[str, str] | None = None, s3=s3_adapter, s4=s4_adapter) -> dict:
    issuer = IdIssuer(Path(run_dir) / "id_counters.json")
    s4_out = step6_s4(run_dir, issuer, run_id, s4)
    cov = step7_links_s3(run_dir, issuer, run_id, s3)
    res = impact = None
    if change:
        res, impact = step8_change(run_dir, issuer, run_id, *change, s3=s3)
    return {"s4": s4_out, "coverage": cov, "change": res, "impact": impact}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--from-run", required=True); ap.add_argument("--run-id", required=True)
    ap.add_argument("--change", nargs=2, metavar=("REQUIREMENT_ID", "NEW_TEXT"))
    a = ap.parse_args()
    out = ROOT / "runs" / a.run_id
    if out.exists():
        raise SystemExit(f"{out} already exists; IDs are never reused, so pick a new --run-id")
    shutil.copytree(a.from_run, out)
    try:
        run(out, run_id=a.run_id, change=tuple(a.change) if a.change else None)
    except NotImplementedError as e:
        raise SystemExit(f"stopped: {e}. Fill in the adapter, then re-run with a new --run-id ({out} kept for inspection).")
    print("wrote", out)
