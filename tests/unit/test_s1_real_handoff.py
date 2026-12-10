"""S1 adapter on REAL RaAAR files from M1's handoff (2026-11-20): the first 30 lines of DAMIR
processed/train.jsonl and the first 30 rows of rq12_final_outputs/detection/roberta/seed_42/fold_2/predictions.csv.
All 30 real predictions are 0, so the issue-building path is checked with one real record and a real-format row
whose predicted_binary is set to 1 (marked as constructed below)."""
import csv
import json
import re
from pathlib import Path

import pytest

from integration.adapters.s1_adapter import detect_issues, pronoun_offsets
from shared.ids import IdIssuer
from shared.io import write_items

H = Path(__file__).resolve().parents[2] / "external" / "s1_handoff_2026-11-20" / "S1_handoff"
pytestmark = pytest.mark.skipif(not H.exists(), reason="S1 handoff not unpacked")


@pytest.fixture(scope="module")
def real():
    recs = [json.loads(l) for l in (H / "records_sample.jsonl").open(encoding="utf-8")]
    rows = list(csv.DictReader((H / "predictions_rq12_sample.csv").open(encoding="utf-8")))
    ctx = list(dict.fromkeys(r["context"] for r in recs))
    reqs = [{"requirement_id": f"REQ-{i + 1:04d}", "version": 1, "source_id": f"ctx{i + 1}", "text": t,
             "status": "active"} for i, t in enumerate(ctx)]
    return recs, {r["id"]: r for r in rows}, reqs


def test_files_line_up(real):
    recs, preds, _ = real
    assert len(recs) == len(preds) == 30
    assert all(preds[r["id"]]["pronoun"] == r["pronoun"] for r in recs)


def test_every_pronoun_located(real):
    recs, _, _ = real
    convs = {}
    for r in recs:
        s, e, conv = pronoun_offsets(r, r["context"])
        assert s is not None, r["id"]
        assert r["context"][s:e].lower() == r["pronoun"].lower(), r["id"]
        convs[conv] = convs.get(conv, 0) + 1
        toks = list(re.finditer(r"\w+|[^\w\s]", r["context"]))
        p = int(r["position"])
        if p < len(toks) and toks[p].group(0).lower() == r["pronoun"].lower():
            assert (s, conv) == (toks[p].start(), "token_index"), r["id"]
    assert convs["token_index"] == 18 and "char_offset" not in convs


def test_real_predictions_no_issue_gold_unused(real):
    recs, preds, reqs = real
    out = detect_issues(reqs, issuer=IdIssuer(), raaar_records=recs, raaar_predictions=preds)
    assert out["issues"] == []  # all 30 real predictions are 0; the 10 gold-ambiguous records are not turned into issues
    assert [d["status"] for d in out["diagnostics"]] == ["not_implemented"]  # every context was assessed


def test_issue_from_real_record_validates(real, tmp_path):
    recs, preds, reqs = real
    rec = next(r for r in recs if r["id"] == "RS3-211")  # "their" twice; found by the nearest-occurrence rule
    row = {**preds["RS3-211"], "predicted_binary": "1"}  # CONSTRUCTED: real row with the prediction flipped to 1
    req = next(q for q in reqs if q["text"] == rec["context"])
    out = detect_issues([req], issuer=IdIssuer(), raaar_records=[rec], raaar_predictions={"RS3-211": row})
    (iss,) = out["issues"]
    ev = iss["evidence"][0]
    assert ev["verified"] and rec["context"][ev["char_start"]:ev["char_end"]] == "their"
    assert iss["extensions"]["position_convention"] == "token_index_nearest"
    write_items(tmp_path, "issues", out["issues"], run_id="t", generated_by="S1", diagnostics=out["diagnostics"])
    write_items(tmp_path, "clarification_questions", out["clarification_questions"], run_id="t", generated_by="S1")
