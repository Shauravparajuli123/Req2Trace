"""M1 issue detectors, connected through an adapter.

M1's detector code is NOT changed or copied into the integration: it stays as received in
    external/s1_detectors_2026-12-05/RaAAR_M1_Missing_Info_Integration_Handoff/missing_information_detector.py
(rule-based, standard library only, handoff of 5 Dec 2026). This file loads it, calls
`detect_missing_information`, and converts each record to the detector format below.

What M1's code covers (their own list): `missing_information` only, with five rules
    PASSWORD_RESET_VERIFICATION, NOTIFICATION_TRIGGER, NOTIFICATION_RECIPIENT, NOTIFICATION_CHANNEL, REPORT_RECIPIENT.

The other issue types of the brief (vague-word and pronoun ambiguity, untestable, more missing information, compound,
overlap, conflict, inconsistency) come from integration/issue_rules.py, added in the integration layer, not M1.
Those issues carry `method: "rule:<name> (integration)"` and `extensions.author: "integration"`.
`detect(reqs, integration_rules=False)` runs M1's code alone (used to score their part separately).

Conversion (integration, not M1):
  * requirement id: M1 normalises ids itself; we pass our `ref` ("REQ-0001@v1") as `id` and check that the
    same ref comes back, so the issue attaches to the right requirement version.
  * quote, explanation, question, rule_id, source, status, offsets: copied from M1's record.
  * missing_item: M1's records have no such field. MISSING_ITEM below restates each rule's clarification
    question as a phrase so M2 can write "<missing item> shall be specified (TBD, see CQ-...)". It is marked
    `missing_item_by: integration` in extensions.

Detector format (what `detect` returns; the S1 adapter adds IDs and re-checks every quote):
    {"issue_type", "requirement_ids": [ref], "quotes": [{"requirement_id", "quote"}], "explanation", "question",
     "method", optional "source_type", "severity", "confidence", "missing_item", "extensions"}
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
S1_MODULE = (ROOT / "external" / "s1_detectors_2026-12-05" / "RaAAR_M1_Missing_Info_Integration_Handoff"
             / "missing_information_detector.py")

# rule_id -> phrase that can start a sentence; restates M1's clarification question for that rule
MISSING_ITEM = {
    "PASSWORD_RESET_VERIFICATION": "how the user's identity is verified before a password reset",
    "NOTIFICATION_TRIGGER": "the event that triggers the notification",
    "NOTIFICATION_RECIPIENT": "the recipient of the notification",
    "NOTIFICATION_CHANNEL": "the delivery channel of the notification",
    "REPORT_RECIPIENT": "the recipient of the report",
}

# issue types these detectors cover (M1's code + additional rules); the S1 adapter reports any other type
# as `not_implemented`
COVERS = ["missing_information", "ambiguity", "untestable", "compound", "overlap", "conflict", "inconsistency"]

_module = None


def _load():
    global _module
    if _module is None:
        if not S1_MODULE.exists():
            raise NotImplementedError(f"M1's detector not found at {S1_MODULE}")
        spec = importlib.util.spec_from_file_location("s1_missing_information_detector", S1_MODULE)
        _module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(_module)
    return _module


def detect(requirements: list[dict], *, integration_rules: bool = True) -> list[dict]:
    out = m1(requirements)
    if integration_rules:
        from integration import issue_rules
        out += issue_rules.detect(requirements)
    return out


def m1(requirements: list[dict]) -> list[dict]:
    """M1's missing-information detector, converted to the detector format"""
    mod = _load()
    found = mod.detect_missing_information([{"id": r["ref"], "text": r["text"]} for r in requirements])
    refs = {r["ref"] for r in requirements}
    out = []
    for rec in found:
        ref = rec["requirement_id"]
        if ref not in refs:  # would mean M1's id normalisation changed our ref; the adapter then drops it
            ref = rec.get("original_requirement_id", ref)
        rule = rec.get("rule_id")
        ev = rec.get("evidence") or {}
        item = {"issue_type": rec.get("issue_type", "missing_information"), "requirement_ids": [ref],
                "quotes": [{"requirement_id": ref, "quote": ev.get("quote", "")}],
                "explanation": rec.get("explanation"), "question": rec.get("clarification_question"),
                "method": f"rule:{rule}" if rule else "rule", "source_type": (rule or "missing_information").lower(),
                "confidence": None,
                "extensions": {"rule_id": rule, "s1_source": rec.get("source"), "s1_status": rec.get("status"),
                               "s1_local_issue_id": rec.get("issue_id"),
                               "s1_offsets": [ev.get("start"), ev.get("end")]}}
        if rule in MISSING_ITEM:
            item["missing_item"] = MISSING_ITEM[rule]
            item["extensions"]["missing_item_by"] = "integration"
        out.append(item)
    return out
