"""Read and write the shared JSON files with the D.1 envelope; validate every item before writing (guide D.1, H.6).

A failed validation raises ContractError naming the file kind, the item and the field, so a run stops at the stage
that produced bad output.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from jsonschema import Draft202012Validator
from referencing import Registry, Resource

SCHEMA_DIR = Path(__file__).parent / "schemas"
SCHEMA_VERSION = "1.0"

# file kind (file name without .json) -> item schema
KINDS = {"requirements": "requirement", "issues": "issue", "clarification_questions": "clarification_question",
         "classifications": "classification", "resolutions": "resolution",
         "refined_requirements": "refined_requirement",
         # steps 6-9 (S4, S3, change handler)
         "use_cases": "use_case", "class_diagram": "class_diagram", "code_skeletons": "code_skeleton",
         "trace_links": "trace_link", "requirement_changes": "requirement_change", "change_impact": "change_impact",
         "coverage_report": "coverage_report", "artifact_evaluation": "coverage_report"}


class ContractError(ValueError):
    pass


def _load_schemas():
    schemas = {p.name.removesuffix(".schema.json"): json.loads(p.read_text()) for p in SCHEMA_DIR.glob("*.schema.json")}
    registry = Registry().with_resources((s["$id"], Resource.from_contents(s)) for s in schemas.values())
    for s in schemas.values():
        Draft202012Validator.check_schema(s)
    return {k: Draft202012Validator(s, registry=registry) for k, s in schemas.items()}


VALIDATORS = _load_schemas()


def validate_items(kind: str, items: list[dict]) -> None:
    v = VALIDATORS[KINDS[kind]]
    for i, item in enumerate(items):
        errs = sorted(v.iter_errors(item), key=lambda e: list(e.path))
        if errs:
            e = errs[0]
            key = item.get(next((k for k in item if k.endswith("_id")), ""), f"#{i}") if isinstance(item, dict) else f"#{i}"
            field = "/".join(map(str, e.absolute_path)) or "(item)"
            raise ContractError(f"{kind}: item {key}: field {field}: {e.message}")


def envelope(kind: str, items: list[dict], *, run_id: str, generated_by: str,
             diagnostics: list[dict] | None = None) -> dict:
    validate_items(kind, items)
    env = {"schema_version": SCHEMA_VERSION, "run_id": run_id, "generated_by": generated_by,
           "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "items": items}
    if diagnostics is not None:
        env["diagnostics"] = diagnostics
    errs = list(VALIDATORS["envelope"].iter_errors(env))
    if errs:
        raise ContractError(f"{kind}: envelope: {errs[0].message}")
    return env


def write_items(run_dir: str | Path, kind: str, items: list[dict], *, run_id: str, generated_by: str,
                diagnostics: list[dict] | None = None) -> Path:
    env = envelope(kind, items, run_id=run_id, generated_by=generated_by, diagnostics=diagnostics)
    p = Path(run_dir) / f"{kind}.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(env, indent=1, ensure_ascii=False) + "\n")
    return p


def read_envelope(path: str | Path, kind: str | None = None) -> dict:
    p = Path(path)
    env = json.loads(p.read_text())
    errs = list(VALIDATORS["envelope"].iter_errors(env))
    if errs:
        raise ContractError(f"{p.name}: envelope: {errs[0].message}")
    validate_items(kind or p.stem, env["items"])
    return env


def read_items(path: str | Path, kind: str | None = None) -> list[dict]:
    return read_envelope(path, kind)["items"]
