"""M1 detectors (integration/adapters/s1_detectors.py) on the labelled test set data/s1_testset/.

Part A uses the FAKE detectors of tests/fakes to test the plumbing: converter, quote checks, scoring and the
pipeline hook that replaces the hand-written R1 issue. Part B runs M1's REAL detectors and is skipped while
`detect` still raises NotImplementedError.
"""
import pytest

from integration.adapters import s1_detectors
from integration.adapters.s1_adapter import convert_detector_issues
from integration.run_s1_s2 import run
from integration.score_s1_detectors import load_testset, run_detectors
from shared.ids import IdIssuer
from shared.io import read_envelope, read_items, write_items
from tests.fakes import fake_s1_detectors as fake

# issue-type groups the brief asks for; each must be found at least once
GROUPS = [{"missing_information"}, {"ambiguity", "untestable"}, {"compound"}, {"overlap"}, {"conflict"},
          {"inconsistency"}]


def _real_detect(reqs):
    try:
        return s1_detectors.detect(reqs)
    except NotImplementedError as e:
        pytest.skip(str(e))


def check_contract(issues, questions, diags, tmp_path):
    write_items(tmp_path, "issues", issues, run_id="t", generated_by="S1", diagnostics=diags)  # schema check
    write_items(tmp_path, "clarification_questions", questions, run_id="t", generated_by="S1")
    assert all(e["verified"] for i in issues for e in i["evidence"])
    assert all(i["detected_by"] == "S1" and i["method"] for i in issues)


# ---------- Part A: plumbing with the fake ----------
def test_fake_scores_full_recall(tmp_path):
    reqs, expected, issues, questions, diags, s = run_detectors(fake.detect)
    check_contract(issues, questions, diags, tmp_path)
    assert s["recall"] == 1.0 and s["extras"] == [] and diags == []


def test_bad_quote_is_dropped_and_reported():
    reqs, _ = load_testset()
    raw = [{"issue_type": "ambiguity", "requirement_ids": [reqs[2]["ref"]],
            "quotes": [{"requirement_id": reqs[2]["ref"], "quote": "loads quickly"}],  # not in R3's text
            "explanation": "x", "question": None, "method": "rule:test"}]
    issues, _, diags = convert_detector_issues(raw, reqs, issuer=IdIssuer())
    assert issues == [] and diags[0]["status"] == "warning" and "not found" in diags[0]["message"]


def test_pipeline_uses_detectors_instead_of_fixture(tmp_path):
    run(tmp_path, run_id="t", detectors=fake)
    iss = read_items(tmp_path / "issues.json")
    r1 = [i for i in iss if i["requirement_ids"] == ["REQ-0001@v1"]]
    assert r1 and all(i["detected_by"] == "S1" for i in iss)  # the hand-written fixture is not used
    assert r1[0]["issue_type"] == "missing_information" and r1[0]["quality_attribute"] == "Security"
    diags = read_envelope(tmp_path / "issues.json").get("diagnostics", [])
    # no "not_implemented" any more; only pronouns that RaAAR has no saved prediction for are reported
    assert all(d["status"] == "not_assessed" and "pronoun" in d["message"] for d in diags)
    res = read_items(tmp_path / "resolutions.json")
    assert any(x["issue_id"] == r1[0]["issue_id"] and x["resolution_type"] == "add_detail" for x in res)
    assert read_items(tmp_path / "refined_requirements.json")[0]["previous_version"] == "REQ-0001@v1"


# ---------- Part B: M1's real detectors ----------
def test_real_detectors_contract(tmp_path):
    reqs, _ = load_testset()
    raw = _real_detect(reqs)
    issues, questions, diags = convert_detector_issues(raw, reqs, issuer=IdIssuer())
    check_contract(issues, questions, diags, tmp_path)
    assert not diags, [d["message"] for d in diags]  # every returned issue had valid requirements and quotes


def test_real_detectors_cover_every_issue_type():
    try:
        reqs, expected, issues, questions, diags, s = run_detectors()
    except NotImplementedError as e:
        pytest.skip(str(e))
    found_types = {r["found_type"] for r in s["rows"] if r["found"]}
    missing = [sorted(g) for g in GROUPS if not g & found_types]
    assert not missing, f"no labelled issue found for: {missing}. Run: python -m integration.score_s1_detectors"


def test_real_detectors_in_pipeline_r1(tmp_path):
    _real_detect([])  # skip early if not implemented
    run(tmp_path, run_id="t")
    iss = read_items(tmp_path / "issues.json")
    r1 = [i for i in iss if i["requirement_ids"] == ["REQ-0001@v1"] and i["issue_type"] == "missing_information"]
    assert r1, "R1 (password reset) should get a missing_information issue from M1's detectors"
    assert r1[0]["detected_by"] == "S1"
    assert read_items(tmp_path / "refined_requirements.json"), "no refined version: the resolution needs an edit"
