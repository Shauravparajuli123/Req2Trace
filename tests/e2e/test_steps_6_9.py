"""Guide H.8 steps 6-9 on the R1 run (runs/s1s2-2026-12-05 = finished steps 1-5).

Part A runs the orchestrator with the FAKE S3/S4 of tests/fakes (tests the shared plumbing: schemas, links,
change handler). Part B runs the same contract checks on the REAL adapters in integration/adapters/ and is skipped
while a student's functions still raise NotImplementedError.
"""
import shutil
from pathlib import Path

import pytest

from integration import run_s3_s4
from integration.adapters import s3_adapter, s4_adapter
from shared import links as L
from shared.ids import IdIssuer
from shared.io import read_items, write_items
from shared.state import active_versions, all_versions, artifacts, load
from tests.fakes.fake_s3_s4 import FakeS3, FakeS4

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "runs" / "s1s2-2026-12-05"
CHANGE = ("REQ-0001", "The system shall allow users to reset their password using MFA.")


def _run(tmp_path, s3, s4, change=CHANGE):
    d = tmp_path / "run"
    shutil.copytree(BASE, d)
    try:
        res = run_s3_s4.run(d, run_id="test-s3s4", change=change, s3=s3, s4=s4)
    except NotImplementedError as e:
        pytest.skip(str(e))
    return d, res


# ---------- contract checks shared by Part A and Part B ----------
def check_s4_contract(d):
    versions = {v["ref"] for v in all_versions(d)}
    a = artifacts(d)
    uc_ids = {u["use_case_id"] for u in a["use_cases"]}
    cls_ids = {c["class_id"] for c in a["classes"]}
    assert a["use_cases"], "S4 produced no use case"
    assert any("REQ-0001@v2" in u["derived_from"] for u in a["use_cases"]), "no use case derived from R1 (REQ-0001@v2)"
    for u in a["use_cases"]:
        assert u["derived_from"] and set(u["derived_from"]) <= versions, u["use_case_id"]
    for c in a["classes"]:
        assert c["class_id"] == "CLS-" + c["name"], c["class_id"]
        assert c["derived_from"] and set(c["derived_from"]) <= uc_ids | versions, c["class_id"]
    for c in a["code"]:
        assert set(c["implements"]) <= cls_ids and set(c["derived_from"]) <= cls_ids | uc_ids | versions, c["code_id"]
        assert c["compiles"] is not False, c["code_id"]
        assert (d / c["path"]).exists(), f"{c['code_id']}: file {c['path']} not found in the run folder"


def check_links(d):
    links = load(d, "trace_links")
    ids = [l["link_id"] for l in links]
    assert len(ids) == len(set(ids))
    have = {(l["source_id"], l["link_type"], l["target_id"]) for l in links}
    assert ("REQ-0001@v1", "has_issue", "ISS-0001") in have and ("ISS-0001", "resolved_by", "RES-0001") in have
    assert ("REQ-0001@v1", "refined_to", "REQ-0001@v2") in have
    assert any(s == "REQ-0001@v2" and t == "realized_by" for s, t, _ in have)
    return links


def check_change(d, res, impact):
    assert res["new_version"] == "REQ-0001@v3" and res["old_version"] == "REQ-0001@v2"
    v = {x["ref"]: x["status"] for x in all_versions(d)}
    assert v["REQ-0001@v2"] == "superseded" and v["REQ-0001@v3"] == "active" and v["REQ-0001@v1"] == "superseded"
    assert read_items(d / "requirement_changes.json")[0]["to_version"] == "REQ-0001@v3"
    assert any(l["source_id"] == "REQ-0001@v2" and l["link_type"] == "refined_to" and l["target_id"] == "REQ-0001@v3"
               and l["created_by"] == "change_handler" for l in load(d, "trace_links"))
    links = load(d, "trace_links")
    reach = {l["target_id"] for l, _ in L.downstream(links, "REQ-0001@v2", statuses=("suspect",))}
    a = artifacts(d)
    arts = {u["use_case_id"] for u in a["use_cases"]} | {c["class_id"] for c in a["classes"]} | {c["code_id"] for c in a["code"]}
    expected = reach & arts
    assert expected, "no artifact downstream of REQ-0001@v2"
    found = {i["artifact_id"] for i in impact["impacted"]}
    assert expected <= found, f"impact misses {sorted(expected - found)}"  # recall 1.0 on the explicit chain
    assert set(res["links_marked_suspect"]) <= set(impact["links_marked_suspect"])
    read_items(d / "change_impact.json")


def check_unsupported_class(d, s3):
    """Step 9: a hand-made class with no source must be reported as unsupported."""
    issuer = IdIssuer(d / "id_counters.json")
    cd = load(d, "class_diagram")
    cd[0]["classes"].append({"class_id": "CLS-ReportExporter", "name": "ReportExporter", "attributes": [],
                             "methods": [], "derived_from": []})
    write_items(d, "class_diagram", cd, run_id="test", generated_by="manual")
    links = L.update_links(d, issuer, run_id="test")
    cov = s3.coverage(active_versions(d), artifacts(d), links)
    assert "CLS-ReportExporter" in {u["artifact_id"] for u in cov["unsupported_artifacts"]}


# ---------- Part A: shared plumbing with fakes ----------
def test_fake_steps_6_9(tmp_path):
    d, res = _run(tmp_path, FakeS3, FakeS4)
    check_s4_contract(d)
    links = check_links(d)
    cov = read_items(d / "coverage_report.json")[0]
    assert cov["uncovered_requirements"] == ["REQ-0002@v1"] and cov["unsupported_artifacts"] == []
    designed = {l["target_id"] for l in links if l["link_type"] == "designed_by"}
    assert designed == {"CLS-User", "CLS-AuthenticationService", "CLS-PasswordResetService"}
    check_change(d, res["change"], res["impact"])
    impacted = {i["artifact_id"] for i in res["impact"]["impacted"]}
    assert {"UC-01", "CLS-AuthenticationService", "CODE-src/authentication_service.py"} <= impacted
    check_unsupported_class(d, FakeS3)


def test_update_links_is_idempotent(tmp_path):
    d, _ = _run(tmp_path, FakeS3, FakeS4, change=None)
    before = load(d, "trace_links")
    after = L.update_links(d, IdIssuer(d / "id_counters.json"), run_id="again")
    assert [l["link_id"] for l in after] == [l["link_id"] for l in before]


# ---------- Part B: the real adapters (skipped until filled in) ----------
def test_real_s4_with_fake_s3(tmp_path):
    d, res = _run(tmp_path, FakeS3, s4_adapter)
    check_s4_contract(d); check_links(d); check_change(d, res["change"], res["impact"])


def test_real_s3_with_fake_s4(tmp_path):
    d, res = _run(tmp_path, s3_adapter, FakeS4)
    check_links(d); check_change(d, res["change"], res["impact"])
    for l in load(d, "trace_links"):
        if l["created_by"] == "S3":
            assert l["method"] in ("embedding", "rule", "manual") and l["link_type"] == "traces_to"
    check_unsupported_class(d, s3_adapter)


def test_real_s3_and_s4(tmp_path):
    d, res = _run(tmp_path, s3_adapter, s4_adapter)
    check_s4_contract(d); check_links(d); check_change(d, res["change"], res["impact"])
    check_unsupported_class(d, s3_adapter)
