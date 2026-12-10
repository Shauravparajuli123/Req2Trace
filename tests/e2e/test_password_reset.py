"""Guide H.8 steps 1-5 for R1 (password reset): ingest -> S1 -> S2 classify -> S2 resolve -> refine.

S2 uses the cached EVIDENT-RC run in cache/ (produced by a real run: Qwen2.5-3B-Instruct, Mac MPS, prompt v4,
n = 5, k = 8, seed 42). Set S2_LIVE=1 to run EVIDENT-RC again if the cache does not match.
The R1 issue is a labelled manual reference fixture: M1's RaAAR has no missing-information detector.
"""
import os

import pytest

from integration.run_s1_s2 import run
from shared.io import read_items
from shared.verify import quote_in_text

R1_TEXT = "The system shall allow users to reset their password."


@pytest.fixture(scope="module")
def out(tmp_path_factory):
    d = tmp_path_factory.mktemp("run")
    res = run(d, run_id="test-r1", live=os.environ.get("S2_LIVE") == "1", detectors=None)
    return d, res


def by(items, key, val):
    hits = [i for i in items if i[key] == val]
    assert hits, f"no item with {key} = {val}"
    return hits[0]


def test_step1_ingest(out):
    d, _ = out
    reqs = read_items(d / "requirements.json")  # validates against the schema
    r1 = by(reqs, "source_id", "R1")
    assert (r1["requirement_id"], r1["version"], r1["text"]) == ("REQ-0001", 1, R1_TEXT)


def test_step2_s1_issue_and_question(out):
    d, res = out
    iss = by(read_items(d / "issues.json"), "issue_id", "ISS-0001")
    assert iss["requirement_ids"] == ["REQ-0001@v1"]
    assert iss["issue_type"] == "missing_information"
    assert iss["detected_by"] == "reference_fixture"  # honest label: not S1 model output
    ev = iss["evidence"][0]
    assert (ev["quote"], ev["char_start"], ev["char_end"], ev["verified"]) == ("reset their password", 32, 52, True)
    assert R1_TEXT[ev["char_start"]:ev["char_end"]] == ev["quote"]
    cq = by(read_items(d / "clarification_questions.json"), "question_id", "CQ-0001")
    assert cq["issue_id"] == "ISS-0001" and "verify" in cq["question"] and "identity" in cq["question"]
    assert iss["clarification_question_ids"] == ["CQ-0001"]
    # R1 has the pronoun "their", but there is no saved RaAAR prediction for it: reported, not invented
    diag = [x for x in res["diagnostics"] if x["requirement_id"] == "REQ-0001@v1"]
    assert diag and diag[0]["status"] == "not_assessed"


def test_step3_s2_classification(out):
    d, _ = out
    c = by(read_items(d / "classifications.json"), "requirement_id", "REQ-0001@v1")
    assert c["classification_id"] == "CLF-REQ-0001@v1"
    assert c["is_functional"] is True
    if c["is_quality"]:
        assert c["quality_attribute"] == "Security"
    else:
        assert c["category"] == "functional" and c["quality_attribute"] is None
    f_ev = [e for e in c["evidence"] if e["aspect"] == "F"]
    assert len(f_ev) == 1 and f_ev[0]["verified"] and quote_in_text(f_ev[0]["quote"], R1_TEXT)
    assert "reset their password" in f_ev[0]["quote"]
    assert all(e["verified"] for e in c["evidence"])
    assert c["provenance"]["prompt_hash"] == "443b9c01876d"


def test_step4_issue_classified_and_resolution(out):
    d, _ = out
    iss = by(read_items(d / "issues.json"), "issue_id", "ISS-0001")
    assert iss["category"] == "missing_information"
    assert iss["quality_attribute"] == "Security"
    res = by(read_items(d / "resolutions.json"), "issue_id", "ISS-0001")
    assert res["resolution_id"] == "RES-0001" and res["resolution_type"] == "add_detail"
    assert res["requirement_id"] == "REQ-0001@v1" and res["clarification_question_id"] == "CQ-0001"
    assert res["status"] == "proposed" and res["approved_by"] is None


def test_step5_refined_version(out):
    d, _ = out
    v2 = by(read_items(d / "refined_requirements.json"), "requirement_id", "REQ-0001")
    assert v2["version"] == 2 and v2["previous_version"] == "REQ-0001@v1"
    assert v2["applied_resolution_ids"] == ["RES-0001"]
    assert v2["text"].startswith(R1_TEXT) and "verify the user's identity" in v2["text"]
    v1 = by(read_items(d / "requirements.json"), "requirement_id", "REQ-0001")
    assert v1["version"] == 1 and v1["status"] == "superseded" and v1["text"] == R1_TEXT
