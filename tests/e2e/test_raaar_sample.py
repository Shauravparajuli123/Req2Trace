"""Steps 1-5 on REAL M1 data: 28 DAMIR contexts (data/demo/raaar_sample/, built by
integration/make_raaar_demo.py from M1's 2026-11-20 handoff) with RaAAR's real rq12 predictions.

S2 reads its cached EVIDENT-RC run (Qwen2.5-3B-Instruct, Mac MPS, prompt v4, n = 5, k = 8, seed 42); set S2_LIVE=1
to run it again. All 30 real RaAAR predictions are 0, so S1 reports no issue and steps 4-5 have nothing to resolve:
this test checks that the pipeline carries real S1 output through honestly, not that RaAAR finds ambiguity.
"""
import os

import pytest

from integration.adapters.s1_adapter import load_raaar, repair_text
from integration.run_s1_s2 import ROOT, run
from shared.io import read_envelope, read_items

D = ROOT / "data" / "demo" / "raaar_sample"


def test_repair_text():
    assert repair_text("a â€œmost probableâ€\x9d value") == "a “most probable” value"
    assert repair_text("plain text") == "plain text"
    assert repair_text(None) is None


def test_load_raaar_real_files():
    recs, preds = load_raaar(D / "records_sample.jsonl", D / "predictions_rq12_sample.csv")
    assert len(recs) == len(preds) == 30
    assert not any("â€" in r["context"] for r in recs)


@pytest.fixture(scope="module")
def out(tmp_path_factory):
    d = tmp_path_factory.mktemp("raaar")
    res = run(d, run_id="test-raaar", input_txt=D / "requirements.txt", reference_issues=None,
              raaar_records=D / "records_sample.jsonl", raaar_predictions=D / "predictions_rq12_sample.csv",
              live=os.environ.get("S2_LIVE") == "1", detectors=None)
    return d, res


def test_real_s1_output_carried_through(out):
    d, res = out
    reqs = read_items(d / "requirements.json")
    assert len(reqs) == 28 and all(r["status"] == "active" for r in reqs)  # nothing refined, nothing superseded
    env = read_envelope(d / "issues.json")
    assert env["items"] == []  # all real predictions are 0; gold labels (10 ambiguous) are not used
    assert [x["status"] for x in env["diagnostics"]] == ["not_implemented"]  # every requirement was assessed
    assert read_items(d / "clarification_questions.json") == []
    assert read_items(d / "resolutions.json") == [] and read_items(d / "refined_requirements.json") == []


def test_s2_classifies_every_real_requirement(out):
    d, _ = out
    reqs = {f"{r['requirement_id']}@v{r['version']}" for r in read_items(d / "requirements.json")}
    clf = read_items(d / "classifications.json")
    assert {c["requirement_id"] for c in clf} == reqs
    assert all(e["verified"] for c in clf for e in c["evidence"])
    assert all(c["provenance"]["prompt_hash"] == "443b9c01876d" for c in clf)
