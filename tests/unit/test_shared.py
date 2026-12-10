import sys
from pathlib import Path

import pytest

from shared.ids import IdIssuer, assign_requirement_ids, classification_id, parse_versioned, versioned
from shared.io import ContractError, read_items, write_items
from shared.verify import check_evidence, locate, make_evidence, norm, quote_in_text

R1 = "The system shall allow users to reset their password."


def test_ids(tmp_path):
    iss = IdIssuer(tmp_path / "c.json")
    assert [iss.next("ISS"), iss.next("ISS"), iss.next("TL")] == ["ISS-0001", "ISS-0002", "TL-00001"]
    assert IdIssuer(tmp_path / "c.json").next("ISS") == "ISS-0003"  # persisted: never reused
    assert versioned("REQ-0001", 2) == "REQ-0001@v2" and parse_versioned("REQ-0001.a@v3") == ("REQ-0001.a", 3)
    assert classification_id("REQ-0001@v1") == "CLF-REQ-0001@v1"
    with pytest.raises(ValueError):
        parse_versioned("REQ-0001")
    with pytest.raises(ValueError):
        assign_requirement_ids([{"source_id": "R1", "text": "a b c"}, {"source_id": "R1", "text": "d e f"}], IdIssuer())


def test_verify():
    assert quote_in_text("Reset  their\npassword", R1)
    assert not quote_in_text("change their password", R1) and not quote_in_text("", R1)
    assert locate("reset their password", R1) == (32, 52)
    ev = make_evidence("EVD-0001", "REQ-0001@v1", "reset their password", R1)
    assert ev["verified"] and (ev["char_start"], ev["char_end"]) == (32, 52)
    assert not check_evidence({**ev, "char_start": 0, "char_end": 20}, R1)  # offsets must point at the quote


def test_norm_matches_evident_rc():
    s2 = Path(__file__).resolve().parents[3] / "EvidentRC" / "c2" / "src" / "evident.py"
    if not s2.exists():
        pytest.skip("EVIDENT-RC source not present")
    src = s2.read_text()
    assert 'return " ".join(str(s).lower().split())' in src  # same rule as shared.verify.norm
    assert norm("  A\tB  c ") == "a b c"


def test_io_rejects_bad_items(tmp_path):
    good = {"requirement_id": "REQ-0001", "version": 1, "text": R1, "status": "active"}
    p = write_items(tmp_path, "requirements", [good], run_id="t", generated_by="test")
    assert read_items(p) == [good]
    with pytest.raises(ContractError, match="requirement_id"):
        write_items(tmp_path, "requirements", [{**good, "requirement_id": "R1"}], run_id="t", generated_by="test")
    clf = {"classification_id": "CLF-REQ-0001@v1", "requirement_id": "REQ-0001@v1", "is_functional": True,
           "is_quality": False, "category": "mixed", "quality_attribute": None, "evidence": [],
           "confidence": 1.0, "needs_review": False, "provenance": {"component": "S2", "method": "x", "model": "m"}}
    with pytest.raises(ContractError):  # category must agree with the booleans
        write_items(tmp_path, "classifications", [clf], run_id="t", generated_by="test")
    with pytest.raises(ContractError):  # Q without attribute
        write_items(tmp_path, "classifications", [{**clf, "is_quality": True}], run_id="t", generated_by="test")
    conflict = {"issue_id": "ISS-0001", "requirement_ids": ["REQ-0001@v1"], "issue_type": "conflict",
                "source_type": "conflict", "evidence": [], "explanation": "x", "detected_by": "S1", "status": "proposed"}
    with pytest.raises(ContractError):  # conflict needs two requirements
        write_items(tmp_path, "issues", [conflict], run_id="t", generated_by="test")
