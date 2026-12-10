"""Build data/demo/raaar_sample/ from M1's handoff (real DAMIR records + real rq12 predictions).

Each distinct RaAAR `context` becomes one input requirement line '<first RaAAR id>: <repaired text>', so the S1
adapter can match records to requirements by identical text. Note: a DAMIR context may hold 2-3 requirement
sentences; here it is kept as one requirement because that is the unit RaAAR assessed.

usage: .venv/bin/python -m integration.make_raaar_demo [--handoff DIR]
"""
import argparse
import shutil
from pathlib import Path

from integration.adapters.s1_adapter import load_raaar

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "demo" / "raaar_sample"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--handoff", default=str(ROOT / "external" / "s1_handoff_2026-11-20" / "S1_handoff"))
    h = Path(ap.parse_args().handoff)
    OUT.mkdir(parents=True, exist_ok=True)
    for f in ("records_sample.jsonl", "predictions_rq12_sample.csv"):
        shutil.copyfile(h / f, OUT / f)
    recs, _ = load_raaar(OUT / "records_sample.jsonl")
    first: dict[str, str] = {}
    for r in recs:
        first.setdefault(r["context"], r["id"])
    lines = ["# Real DAMIR contexts from M1's handoff (processed/train.jsonl, first 30 records).",
             "# One line per distinct context; the ID is the first RaAAR record id for that context."]
    lines += [f"{rid}: {ctx}" for ctx, rid in first.items()]
    (OUT / "requirements.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {OUT} ({len(first)} requirements, {len(recs)} RaAAR records)")


if __name__ == "__main__":
    main()
