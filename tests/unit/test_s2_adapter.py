"""S2 adapter functions that need no model: record conversion, issue classification, templates, refinement."""
from integration.adapters.s2_adapter import (classify_issues, propose_resolutions, refine_requirements, supersede,
                                             to_classification)
from shared.ids import IdIssuer
from shared.io import write_items

R = {"requirement_id": "REQ-0003", "version": 1, "text": "The system shall respond to searches within 2 seconds.",
     "status": "active"}
META = {"component": "S2", "method": "EVIDENT-RC", "model": "m"}


def rec(F, Q, attr, fs=None, qs=None, conf=0.8):
    return {"req_id": "REQ-0003@v1", "F": None if F is None else {"label": F, "span": fs},
            "Q": None if Q is None else {"label": Q, "span": qs}, "attribute": attr, "explanation": "e",
            "samples_verified": 4, "confidence": conf, "needs_review": conf < 0.6, "gold": {"F": 0}}


def test_conversion(tmp_path):
    cs = [to_classification(rec(1, 1, "Performance", "respond to searches", "within 2 seconds"), R["text"], META, IdIssuer()),
          to_classification(rec(None, None, None, conf=0.0), R["text"], META, IdIssuer())]
    assert cs[0]["category"] == "mixed" and [e["aspect"] for e in cs[0]["evidence"]] == ["F", "Q"]
    assert "gold" not in cs[0] and cs[1]["category"] == "unclassified" and cs[1]["needs_review"]
    write_items(tmp_path, "classifications", cs, run_id="t", generated_by="S2")


def test_issue_attribute_and_unknown_type():
    clf = [to_classification(rec(1, 1, "Performance", "respond to searches", "within 2 seconds"), R["text"], META, IdIssuer())]
    iss = [{"issue_id": "ISS-0001", "requirement_ids": ["REQ-0003@v1"], "issue_type": "weird", "source_type": "weird",
            "evidence": [], "explanation": "x", "detected_by": "S1", "status": "proposed"}]
    out = classify_issues(iss, clf)
    assert out[0]["category"] == "other" and out[0]["quality_attribute"] == "Performance"
    assert out[0]["quality_attribute_source"] == "classification" and "category" not in iss[0]


def test_resolution_and_refine(tmp_path):
    iss = [{"issue_id": "ISS-0001", "requirement_ids": ["REQ-0003@v1"], "issue_type": "missing_information",
            "category": "missing_information", "source_type": "x",
            "evidence": [{"evidence_id": "EVD-0001", "requirement_id": "REQ-0003@v1", "quote": "respond", "verified": True}],
            "explanation": "x", "detected_by": "S1", "status": "proposed", "extensions": {"missing_item": "the search scope"}},
           {"issue_id": "ISS-0002", "requirement_ids": ["REQ-0003@v1", "REQ-0004@v1"], "issue_type": "conflict",
            "category": "conflict", "source_type": "x", "evidence": [], "explanation": "x", "detected_by": "S1",
            "status": "proposed"}]
    res = propose_resolutions(iss, [R], issuer=IdIssuer())
    assert [r["resolution_type"] for r in res] == ["add_detail", "resolve_conflict"]
    write_items(tmp_path, "resolutions", res, run_id="t", generated_by="S2")
    ref = refine_requirements([R], res)
    assert len(ref) == 1 and ref[0]["version"] == 2 and ref[0]["text"].endswith("The search scope shall be specified (TBD).")
    assert refine_requirements([R], res, accepted_ids=set()) == []
    assert supersede([R], ref)[0]["status"] == "superseded" and R["status"] == "active"
