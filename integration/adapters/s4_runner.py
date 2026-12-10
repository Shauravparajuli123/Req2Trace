"""Runs req2code (M4) on new requirements. Executed with M4's Python environment as a subprocess of
s4_adapter (like s2_runner.py for M2), so the integration environment needs no spaCy/pydantic/LLM client.

req2code code is not modified: this calls the same functions as `cli.py run` (runner.prepare, runner.get_hint,
agents.run_agents, the PlantUML/Python/Java generators and consistency.check). Only the gold-standard scoring
step of run_task is skipped, because pipeline requirements have no gold.json.

usage: <s4 python> s4_runner.py --s4-dir DIR --items items.json --out OUT_DIR [--model qwen] [--condition B]
       [--seed 1042] [--base-url URL] [--budget 9000] [--max-rounds 2] [--spacy-model en_core_web_sm]
items.json: [{"ref": "REQ-0001@v2", "text": "..."}]   (req2code IDs R1, R2, ... are assigned in this order)
"""
import argparse
import json
import platform
import sys
import time
from pathlib import Path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--s4-dir", required=True); ap.add_argument("--items", required=True)
    ap.add_argument("--out", required=True); ap.add_argument("--model", default="qwen")
    ap.add_argument("--condition", default="B", choices=["A", "B", "C", "D"])
    ap.add_argument("--seed", type=int, default=1042, help="seed of run 1 in the paper")
    ap.add_argument("--base-url"); ap.add_argument("--budget", type=int, default=9000)
    ap.add_argument("--max-rounds", type=int, default=2); ap.add_argument("--spacy-model", default="en_core_web_sm")
    a = ap.parse_args()

    s4 = Path(a.s4_dir).resolve()
    sys.path.insert(0, str(s4))
    from req2code import consistency, runner
    from req2code import llm as L
    from req2code.agents import run_agents
    from req2code.model import java_files, plantuml_class, plantuml_usecase, python_code
    from req2code.step1_input import load_case

    out = Path(a.out).resolve(); out.mkdir(parents=True, exist_ok=True)
    items = json.loads(Path(a.items).read_text())
    id_map = {f"R{i}": it["ref"] for i, it in enumerate(items, 1)}           # req2code ID -> shared versioned ID
    case = "PIPE/input"
    data = out / "s4_data"
    (data / case).mkdir(parents=True, exist_ok=True)
    (data / case / "requirements.json").write_text(json.dumps(
        {"case": case, "domain": "team pipeline",
         "requirements": [{"id": rid, "text": items[i]["text"]} for i, rid in enumerate(id_map)]}, indent=1))
    ctx = runner.Ctx(data, out / "s4_work", out / "s4_out", budget=a.budget, max_rounds=a.max_rounds)

    llm = L.load_models(s4 / "configs" / "models.json", out / "llm_cache")[a.model]
    if a.base_url:
        llm.base_url = a.base_url.rstrip("/")
    llm.ping()                                                     # fail fast with a clear message

    diagnostics, cond = [], a.condition
    if cond in ("B", "C"):
        try:
            runner.prepare(ctx, [case], a.spacy_model, fastcoref=False)   # Step 1 + Step 2a (rules, as in the paper)
        except Exception as e:                                             # e.g. spaCy model not installed
            diagnostics.append({"component": "S4", "status": "warning",
                                "message": f"condition {cond} needs spaCy ({e}); ran condition A (no hint) instead"})
            cond = "A"
    if cond in ("A", "D"):
        d = ctx.prep(case); d.mkdir(parents=True, exist_ok=True)
        (d / "01_input.json").write_text(load_case(data, case).model_dump_json(indent=1))

    t0, log = time.time(), []
    reqs = runner._reqs(ctx, case)
    hint, open_tags = runner.get_hint(ctx, llm, cond, case, 1, log)
    model, report = run_agents(llm, case, reqs, hint, open_tags, a.seed, log, ctx.max_rounds, ctx.budget)
    py, jv = python_code(model), java_files(model)
    (out / "shared_model.json").write_text(model.model_dump_json(indent=1))
    (out / "validation_report.json").write_text(json.dumps(report, indent=1))
    (out / "usecase.puml").write_text(plantuml_usecase(model))
    (out / "class.puml").write_text(plantuml_class(model))
    (out / "code" / "java").mkdir(parents=True, exist_ok=True)
    (out / "code" / "model.py").write_text(py)
    for n, s in jv.items():
        (out / "code" / "java" / n).write_text(s)
    art = consistency.artefacts_from_model(model, py, jv)
    (out / "artefacts.json").write_text(json.dumps(art, indent=1))
    (out / "consistency.json").write_text(json.dumps(consistency.check(art, set(id_map)), indent=1))
    (out / "id_map.json").write_text(json.dumps(id_map, indent=1))
    (out / "log.json").write_text(json.dumps(log, indent=1))
    meta = {"component": "S4", "method": "req2code shared-model pipeline", "condition": cond,
            "requested_condition": a.condition, "model_key": a.model, "model": llm.model, "backend": llm.backend,
            "base_url": llm.base_url, "seed": a.seed, "temperature": 0, "max_rounds": a.max_rounds,
            "budget": a.budget, "llm_calls": len(log), "parse_failures": sum(1 for x in log if not x.get("ok")),
            "seconds": round(time.time() - t0, 1), "python": platform.python_version(),
            "mock": a.model == "mock", "diagnostics": diagnostics}
    (out / "run_meta.json").write_text(json.dumps(meta, indent=1))
    print(json.dumps(meta))


if __name__ == "__main__":
    main()
