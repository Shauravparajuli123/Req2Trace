"""M4 adapter: refined requirements -> use cases, class diagram, code skeletons (guide C.4, D.11-D.13, D.16).

M4's component is req2code (external/s4_req2code/, unchanged apart from one added pattern in its MOCK server
used only by the tests). It runs in its own Python as a subprocess (integration/adapters/s4_runner.py) and needs an
LLM (Qwen2.5-7B-Instruct via Ollama, as in the paper). This adapter only converts req2code's shared model to the
team contract:

  req2code                                  shared contract
  UseCase(id UC1, name, actor, src [R1])    use_cases.json  UC-xx from issuer.next("UC"), derived_from = versioned IDs
  Clazz(name, attributes, methods, src)     class_diagram   CLS-<name>, derived_from = realized use cases + requirements
  Relation(kind, source, target)            relations       generalization -> inheritance, others unchanged
  code/model.py, code/java/<Class>.java     code_skeletons  one unit per file, compiled with py_compile / javac
  consistency.json (req2code checks)        artifact_evaluation.json (D.16)

req2code's own IDs R1, R2, ... are mapped back to the versioned requirement IDs (REQ-0001@v2) through id_map.json.

Settings (environment variables):
  S4_DIR        req2code folder                         default external/s4_req2code
  S4_PYTHON     Python with req2code's requirements     default: the Python running the pipeline
  S4_MODEL      key in configs/models.json              default qwen   (mock = offline mock, tests only)
  S4_CONDITION  A (no hint) or B (full method)          default B
  S4_BASE_URL   override the LLM address                default: OLLAMA_HOST or configs/models.json
  S4_LIVE       0 = only use cached S4 runs              default 1

Results are cached in cache/s4_<key>/ (key = requirement versions + texts + settings), like M2's cache, so a
finished run can be replayed without a GPU.
"""
from __future__ import annotations

import hashlib
import json
import os
import py_compile
import re
import shutil
import subprocess
import sys
from pathlib import Path

from shared.ids import IdIssuer

ROOT = Path(__file__).resolve().parents[2]
RUNNER = Path(__file__).with_name("s4_runner.py")
REL = {"association": "association", "composition": "composition", "aggregation": "aggregation",
       "generalization": "inheritance"}
NAME_OK = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


class CacheMiss(RuntimeError):
    pass


def _settings() -> dict:
    return {"model": os.environ.get("S4_MODEL", "qwen"), "condition": os.environ.get("S4_CONDITION", "B"),
            "seed": int(os.environ.get("S4_SEED", "1042")), "max_rounds": 2, "budget": 9000}


def _cache_key(items, settings):
    blob = json.dumps({"items": items, **settings}, sort_keys=True)
    return hashlib.sha256(blob.encode()).hexdigest()[:12]


def run_req2code(requirements: list[dict], *, cache_dir: str | Path = ROOT / "cache") -> tuple[Path, dict]:
    """Run (or reuse) req2code on the active requirement versions. Returns (run folder, run_meta)."""
    items = [{"ref": r["ref"], "text": r["text"]} for r in requirements]
    st = _settings()
    run_dir = Path(cache_dir) / f"s4_{_cache_key(items, st)}"
    if not (run_dir / "run_meta.json").exists():
        if os.environ.get("S4_LIVE", "1") == "0":
            raise CacheMiss(f"no cached S4 run for this input and settings (looked for {run_dir})")
        run_dir.mkdir(parents=True, exist_ok=True)
        (run_dir / "items.json").write_text(json.dumps(items, indent=1))
        s4_dir = Path(os.environ.get("S4_DIR", ROOT / "external" / "s4_req2code"))
        cmd = [os.environ.get("S4_PYTHON", sys.executable), str(RUNNER), "--s4-dir", str(s4_dir),
               "--items", str(run_dir / "items.json"), "--out", str(run_dir), "--model", st["model"],
               "--condition", st["condition"], "--seed", str(st["seed"]), "--max-rounds", str(st["max_rounds"]),
               "--budget", str(st["budget"])]
        if os.environ.get("S4_BASE_URL"):
            cmd += ["--base-url", os.environ["S4_BASE_URL"]]
        res = subprocess.run(cmd, capture_output=True, text=True)
        (run_dir / "runner.log").write_text(res.stdout + "\n--- stderr ---\n" + res.stderr)
        if res.returncode != 0:
            shutil.rmtree(run_dir / "s4_out", ignore_errors=True)
            (run_dir / "run_meta.json").unlink(missing_ok=True)
            tail = "\n".join(res.stderr.strip().splitlines()[-3:])
            raise RuntimeError(f"S4 runner failed (exit {res.returncode}); see {run_dir / 'runner.log'}\n{tail}")
    return run_dir, json.loads((run_dir / "run_meta.json").read_text())


# The orchestrator calls the three functions below one after another; they share one req2code run.
_STATE: dict = {}


def _diag(status, message, requirement_id=None):
    return {"component": "S4", "requirement_id": requirement_id, "status": status, "message": message}


def generate_use_cases(requirements: list[dict], classifications: list[dict], *, issuer: IdIssuer) -> list[dict]:
    """Active requirement versions -> use_cases.json items (D.11). Classifications are not used by req2code."""
    run_dir, meta = run_req2code(requirements)
    model = json.loads((run_dir / "shared_model.json").read_text())
    id_map = json.loads((run_dir / "id_map.json").read_text())
    diags = [{**d, "requirement_id": None} for d in meta.get("diagnostics", [])]
    if meta.get("mock"):
        diags.append(_diag("warning", "S4 ran with the MOCK LLM (plumbing test only): artifacts are not results"))
    actors = {a["id"]: a["name"] for a in model["actors"]}
    uc_ids = {u["id"]: issuer.next("UC") for u in model["use_cases"]}    # req2code IDs are per run, not stable
    ucs = []
    for u in model["use_cases"]:
        src = [id_map[s] for s in u.get("src", []) if s in id_map]
        if not src:
            diags.append(_diag("warning", f"use case {u['name']!r} has no source requirement in req2code's output"))
        ucs.append({"use_case_id": uc_ids[u["id"]], "name": u["name"],
                    "actors": [actors[u["actor"]]] if u.get("actor") in actors else [],
                    "preconditions": [], "main_flow": [],           # req2code does not generate flows
                    "includes": [uc_ids[x] for x in u.get("includes", []) if x in uc_ids],
                    "extends": [uc_ids[x] for x in u.get("extends", []) if x in uc_ids],
                    "derived_from": src, "diagram_ref": "artifacts/diagrams/use_cases.puml",
                    "extensions": {"s4_id": u["id"], "ambiguity_tags": u.get("tags", [])}})
    covered = {s for u in ucs for s in u["derived_from"]}
    for r in requirements:
        if r["ref"] not in covered:
            diags.append(_diag("warning", "no use case generated for this requirement", r["ref"]))
    _STATE.clear()
    _STATE.update(run_dir=run_dir, meta=meta, model=model, id_map=id_map, uc_ids=uc_ids, diagnostics=diags,
                  requirements=requirements)
    return ucs


def generate_class_diagram(requirements: list[dict], use_cases: list[dict]) -> dict:
    """-> ONE class_diagram.json item (D.12)."""
    model, id_map, uc_ids = _STATE["model"], _STATE["id_map"], _STATE["uc_ids"]
    names = {}
    classes = []
    for c in model["classes"]:
        if not NAME_OK.match(c["name"]):
            _STATE["diagnostics"].append(_diag("warning", f"class name {c['name']!r} is not a valid identifier; skipped"))
            continue
        names[c["id"]] = c["name"]
        realized = [uc_ids[m["realizes"]] for m in c.get("methods", []) if m.get("realizes") in uc_ids]
        src = [id_map[s] for s in c.get("src", []) if s in id_map]
        ext = {"s4_id": c["id"], "kind": c.get("kind", "class")}
        if c.get("literals"):
            ext["literals"] = c["literals"]
        classes.append({
            "class_id": "CLS-" + c["name"], "name": c["name"],
            "attributes": [{"name": a["name"], "type": a.get("type")} for a in c.get("attributes", [])],
            "methods": [{"name": m["name"], "params": [], "returns": "None"} for m in c.get("methods", [])],
            "derived_from": list(dict.fromkeys(realized + src)), "extensions": ext})
    relations = [{"from": "CLS-" + names[r["source"]], "to": "CLS-" + names[r["target"]], "type": REL[r["kind"]]}
                 for r in model["relations"] if r["source"] in names and r["target"] in names]
    for c in classes:
        if not c["derived_from"]:
            _STATE["diagnostics"].append(_diag("warning", f"{c['class_id']} has no source in req2code's output"))
    return {"classes": classes, "relations": relations, "diagram_ref": "artifacts/diagrams/classes.puml"}


def _javac(files: list[Path]) -> bool | None:
    javac = shutil.which("javac")
    if not javac or not files:
        return None
    out = files[0].parent / ".javac_out"
    ok = subprocess.run([javac, "-d", str(out), *map(str, files)], capture_output=True).returncode == 0
    shutil.rmtree(out, ignore_errors=True)
    return ok


def generate_code(class_diagram: dict, *, out_dir: Path, language: str = "python") -> list[dict]:
    """Copy req2code's generated code into the run folder (with a trace header) -> code_skeletons.json (D.13)."""
    run_dir, model, id_map = _STATE["run_dir"], _STATE["model"], _STATE["id_map"]
    out_dir = Path(out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    run_root = out_dir.parent.parent                                   # out_dir = <run>/artifacts/code
    diag_dir = out_dir.parent / "diagrams"; diag_dir.mkdir(exist_ok=True)
    shutil.copy(run_dir / "usecase.puml", diag_dir / "use_cases.puml")
    shutil.copy(run_dir / "class.puml", diag_dir / "classes.puml")
    cls = {c["name"]: c for c in class_diagram["classes"]}
    refs = sorted({r for c in class_diagram["classes"] for r in c["derived_from"] if r.startswith("REQ-")})
    legend = ", ".join(f"{k}={v}" for k, v in id_map.items())
    units = []

    def unit(path: Path, lang: str, implements: list[str], compiles):
        src = {s for c in implements for s in cls[c[4:]]["derived_from"]}
        rel = path.relative_to(run_root).as_posix()
        units.append({"code_id": "CODE-src/" + path.relative_to(out_dir).as_posix(), "language": lang, "path": rel,
                      "implements": implements, "derived_from": implements + sorted(src),
                      "checksum": "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest(), "compiles": compiles,
                      "extensions": {"abs_path": str(path.resolve())}})      # lets S3 read the file text

    # Python: one module with every class (req2code's own output)
    py = out_dir / "model.py"
    py.write_text(f"# trace: {', '.join(refs + ['CLS-' + n for n in cls])}\n"
                  f"# req2code requirement IDs: {legend}\n" + (run_dir / "code" / "model.py").read_text())
    try:
        pyc = py.with_suffix(".pyc.tmp")
        py_compile.compile(str(py), cfile=str(pyc), doraise=True); ok = True
        pyc.unlink(missing_ok=True)
    except py_compile.PyCompileError:
        ok = False
    unit(py, "python", ["CLS-" + n for n in cls], ok)

    # Java: one file per class
    jdir = out_dir / "java"; jdir.mkdir(exist_ok=True)
    jfiles = []
    for f in sorted((run_dir / "code" / "java").glob("*.java")):
        if f.stem not in cls:
            continue
        dst = jdir / f.name
        c = cls[f.stem]
        dst.write_text(f"// trace: {', '.join(c['derived_from'] + [c['class_id']])}\n" + f.read_text())
        jfiles.append(dst)
    jok = _javac(jfiles)
    for f in jfiles:
        unit(f, "java", ["CLS-" + f.stem], jok)
    if jok is None and jfiles:
        _STATE["diagnostics"].append(_diag("not_assessed", "javac not found: Java files were not compiled"))
    return units


def evaluate_artifacts(requirements: list[dict], artifacts: dict) -> dict | None:
    """req2code's own consistency checks (consistency.json) -> one artifact_evaluation.json item (D.16)."""
    cons = json.loads((_STATE["run_dir"] / "consistency.json").read_text())
    active = [r["ref"] for r in requirements]
    covered = sorted({s for u in artifacts["use_cases"] for s in u["derived_from"]})
    ucs_with_class = {s for c in artifacts["classes"] for s in c["derived_from"] if s.startswith("UC-")}
    cls_with_code = {k for c in artifacts["code"] for k in c["implements"]}
    n_uc, n_cls = len(artifacts["use_cases"]), len(artifacts["classes"])
    checks = [{"check": "python_compiles", "passed": bool(cons.get("python_compiles")),
               "detail": cons.get("python_error")},
              {"check": "java_compiles", "passed": cons.get("java_compiles") is not False,
               "detail": None if cons.get("java_compiles") is not None else "javac not available"}]
    for k in ("classes_missing_in_code", "classes_missing_in_diagram"):
        checks.append({"check": k, "passed": not cons.get(k), "detail": ", ".join(cons.get(k) or []) or None})
    for k in ("attribute_mismatches", "method_mismatches", "use_cases_without_actor", "use_cases_without_method",
              "actors_without_use_case", "relations_to_unknown_class"):
        checks.append({"check": k, "passed": cons.get(k, 0) == 0, "detail": f"{cons.get(k, 0)} found"})
    return {"requirements_total": len(active), "requirements_covered": len(set(covered) & set(active)),
            "uncovered_requirements": sorted(set(active) - set(covered)),
            "artifacts_total": n_uc + n_cls + len(artifacts["code"]), "unsupported_artifacts": [],
            "coverage": {"req_to_use_case": round(len(set(covered) & set(active)) / len(active), 3) if active else None,
                         "use_case_to_class": round(len(ucs_with_class) / n_uc, 3) if n_uc else None,
                         "class_to_code": round(len(cls_with_code) / n_cls, 3) if n_cls else None},
            "consistency_checks": checks,
            "extensions": {"source": "req2code consistency.check", "inconsistencies": cons.get("inconsistencies"),
                           "inconsistency_rate": cons.get("inconsistency_rate"),
                           "run": {k: _STATE["meta"].get(k) for k in ("condition", "model", "seed", "llm_calls",
                                                                     "parse_failures", "mock")}}}


def generate_artifacts(requirements: list[dict], classifications: list[dict], *, out_dir: str | Path,
                       issuer: IdIssuer) -> dict:
    """Called by integration/run_s3_s4.py (step 6)."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    ucs = generate_use_cases(requirements, classifications, issuer=issuer)
    cd = generate_class_diagram(requirements, ucs)
    code = generate_code(cd, out_dir=out_dir / "code")
    ev = evaluate_artifacts(requirements, {"use_cases": ucs, "classes": cd["classes"], "code": code})
    return {"use_cases": ucs, "class_diagram": [cd], "code_skeletons": code,
            "artifact_evaluation": [ev] if ev else [], "diagnostics": _STATE.get("diagnostics", [])}
