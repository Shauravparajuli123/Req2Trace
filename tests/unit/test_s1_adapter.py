"""S1 adapter on CONSTRUCTED RaAAR-shaped records (field names from M1's documentation). These test the
format conversion only, not RaAAR's model; no real RaAAR output was available."""
import pytest

from integration.adapters.s1_adapter import detect_issues, normalise_prediction, pronoun_offsets
from shared.ids import IdIssuer
from shared.io import write_items

R2 = "The system shall send the monthly report to the manager after it is approved."
REQ = {"requirement_id": "REQ-0002", "version": 1, "source_id": "R2", "text": R2, "status": "active"}
REC = {"id": "DEMO-1", "context": R2, "pronoun": "it", "position": str(R2.index(" it ") + 1), "source": "constructed",
       "candidates": [{"text": "the monthly report", "label": "correct"}, {"text": "the manager", "label": "inconclusive"}],
       "ambiguity_label": 0}


def test_prediction_formats():
    assert normalise_prediction({"score": "0.9", "predicted_binary": "1"}) == {"predicted": 1, "score": 0.9, "format": "rq12"}
    assert normalise_prediction({"prob_positive": 0.2, "predicted": 0})["format"] == "legacy"
    with pytest.raises(ValueError):
        normalise_prediction({"label": 1})


def test_position_conventions():
    s = R2.index(" it ") + 1
    assert pronoun_offsets(REC, R2) == (s, s + 2, "char_offset")
    tok = R2.split().index("it")
    assert pronoun_offsets({**REC, "position": tok}, R2) == (s, s + 2, "token_index")


def test_anaphora_issue(tmp_path):
    out = detect_issues([REQ], issuer=IdIssuer(), raaar_records=[REC],
                        raaar_predictions={"DEMO-1": {"score": 0.81, "predicted_binary": 1}})
    (iss,) = out["issues"]
    assert iss["issue_type"] == "ambiguity" and iss["source_type"] == "anaphoric_ambiguity"
    assert iss["evidence"][0]["quote"] == "it" and iss["evidence"][0]["verified"]
    assert iss["confidence"] is None and iss["extensions"]["model_score"] == 0.81
    assert out["clarification_questions"][0]["issue_id"] == iss["issue_id"]
    write_items(tmp_path, "issues", out["issues"], run_id="t", generated_by="S1", diagnostics=out["diagnostics"])
    write_items(tmp_path, "clarification_questions", out["clarification_questions"], run_id="t", generated_by="S1")


def test_gold_label_never_used_and_not_assessed():
    rec = {**REC, "ambiguity_label": 1}
    out = detect_issues([REQ], issuer=IdIssuer(), raaar_records=[rec], raaar_predictions={})
    assert out["issues"] == []
    assert any(d["status"] == "not_assessed" and d["requirement_id"] == "REQ-0002@v1" for d in out["diagnostics"])
    out = detect_issues([REQ], issuer=IdIssuer(), raaar_records=[REC],
                        raaar_predictions={"DEMO-1": {"prob_positive": 0.1, "predicted": 0}})
    assert out["issues"] == []  # assessed, nothing found
