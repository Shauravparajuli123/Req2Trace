"""M1 check: run the S1 adapter on your own saved RaAAR files (any size) and see exactly what the shared
pipeline would receive. No model is run and nothing in your files is changed.

usage: python -m integration.check_raaar_files --records processed/damir_all.jsonl \
           --predictions rq12_final_outputs/detection/roberta/seed_42/fold_2/predictions.csv --out check_out

Each distinct RaAAR `context` is treated as one requirement. Writes to --out (schema-validated):
requirements.json, issues.json, clarification_questions.json, and summary.json (printed too).
Records without a prediction row are reported as not_assessed; the `gold` / `ambiguity_label` fields are never used.
"""
import argparse
import collections
import json
from pathlib import Path

from integration.adapters.s1_adapter import detect_issues, load_raaar, normalise_prediction, pronoun_offsets
from shared.ids import IdIssuer, assign_requirement_ids
from shared.io import write_items


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--records", required=True); ap.add_argument("--predictions")
    ap.add_argument("--out", default="check_out")
    a = ap.parse_args()
    out = Path(a.out)
    if (out / "issues.json").exists():
        raise SystemExit(f"{out} already has results; choose a new --out")
    recs, preds = load_raaar(a.records, a.predictions)
    first = {}
    for r in recs:
        first.setdefault(r["context"], r["id"])
    issuer = IdIssuer()
    reqs, _ = assign_requirement_ids([{"source_id": rid, "text": ctx} for ctx, rid in first.items()], issuer,
                                     source_document=Path(a.records).name)
    res = detect_issues(reqs, issuer=issuer, raaar_records=recs, raaar_predictions=preds)
    for kind, items, diag in (("requirements", reqs, None), ("issues", res["issues"], res["diagnostics"]),
                              ("clarification_questions", res["clarification_questions"], None)):
        write_items(out, kind, items, run_id="s1-check", generated_by="S1", diagnostics=diag)

    located = collections.Counter(pronoun_offsets(r, r["context"])[2] for r in recs)
    with_pred = [r for r in recs if r["id"] in preds]
    summary = {
        "records": len(recs), "distinct_contexts_as_requirements": len(reqs),
        "records_with_prediction": len(with_pred),
        "records_without_prediction_not_assessed": len(recs) - len(with_pred),
        "prediction_rows_without_record": len(set(preds) - {r["id"] for r in recs}),
        "predicted_ambiguous": sum(normalise_prediction(preds[r["id"]])["predicted"] == 1 for r in with_pred),
        "issues_written": len(res["issues"]), "questions_written": len(res["clarification_questions"]),
        "pronoun_location_rule": dict(located),
        "pronoun_not_located": [r["id"] for r in recs if pronoun_offsets(r, r["context"])[2] == "unknown"],
        "prediction_format": sorted({normalise_prediction(p)["format"] for p in preds.values()}),
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=1))
    print(json.dumps(summary, indent=1))
    print(f"wrote {out}/")


if __name__ == "__main__":
    main()
