"""Read the current state of a run folder (runs/<run_id>/): which requirement versions are active, and every
artifact ID that exists. Used by the steps 6-9 orchestrator and by S3/S4 adapters."""
from __future__ import annotations

from pathlib import Path

from shared.ids import versioned
from shared.io import read_items


def load(run_dir: str | Path, kind: str) -> list[dict]:
    p = Path(run_dir) / f"{kind}.json"
    return read_items(p) if p.exists() else []


def all_versions(run_dir: str | Path) -> list[dict]:
    """Every requirement version (v1 from requirements.json, v2+ from refined_requirements.json), each with
    `ref` = 'REQ-0001@v2'."""
    out = []
    for r in load(run_dir, "requirements") + load(run_dir, "refined_requirements"):
        out.append({**r, "ref": versioned(r["requirement_id"], r["version"])})
    return out


def active_versions(run_dir: str | Path) -> list[dict]:
    """The requirement versions S4 and S3 work on: status 'active' (superseded and deleted ones are history)."""
    return [r for r in all_versions(run_dir) if r.get("status", "active") == "active"]


def classes(run_dir: str | Path) -> list[dict]:
    return [c for d in load(run_dir, "class_diagram") for c in d["classes"]]


def artifacts(run_dir: str | Path) -> dict[str, list[dict]]:
    """S4 artifacts by type, as the S3 adapter receives them."""
    return {"use_cases": load(run_dir, "use_cases"), "classes": classes(run_dir),
            "code": load(run_dir, "code_skeletons")}


def artifact_ids(run_dir: str | Path) -> dict[str, str]:
    """artifact ID -> artifact type ('use_case', 'class', 'code')."""
    a = artifacts(run_dir)
    out = {u["use_case_id"]: "use_case" for u in a["use_cases"]}
    out.update({c["class_id"]: "class" for c in a["classes"]})
    out.update({c["code_id"]: "code" for c in a["code"]})
    return out
