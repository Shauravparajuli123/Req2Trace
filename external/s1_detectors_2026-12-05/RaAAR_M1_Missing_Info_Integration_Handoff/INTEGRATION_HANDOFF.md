# M1 Integration Handoff — Missing-Information Detector

**Owner:** M1 (RaAAR, anaphoric ambiguity detection)  
**Component:** `missing_information_detector.py`  
**Purpose:** Add a rule-based candidate *missing-information* issue detector to the team's shared requirements pipeline.

## 1. What's in this handoff

| File | Use |
| --- | --- |
| `missing_information_detector.py` | Full, unchanged working detector code; import directly or run via CLI. |
| `test_missing_information_detector.py` | Nine unit tests for rules, exact evidence spans, input loader and IDs. |
| `requirements_demo.txt` | Five example input requirements, including the password reset case shown in the integration demo. |
| `example_results.json` | Example findings from the original starter. |
| `README.md` | Original component instructions and limitations. |
| `INTEGRATION_HANDOFF.md` | This handoff for the integration. |
| `VERIFIED_RUN.txt` | Actual commands/output from a verification run of the packaged code. |

**Important:** This is a *separate* rule-based extension. It is **not** the RoBERTa/SpanBERT anaphoric ambiguity model, not a broad LLM issue detector, and not evidence that all omissions were found. Do not label its findings as ML predictions or confirmed requirements defects.

## 2. Input contract

Simplest Python API (no dependencies beyond Python's standard library):

```python
from missing_information_detector import detect_missing_information

requirements = [
    {"id": "REQ-0001@v1", "text": "The system shall allow users to reset their password."},
    {"id": "REQ-0002@v1", "text": "The system shall send the monthly report to the manager after it is approved."},
]
issues = detect_missing_information(requirements)
```

- Function: `detect_missing_information(requirements: list[dict]) -> list[dict]`.
- Each requirement uses `id` (or `requirement_id`) and `text` (or `requirement`).
- IDs `R1` become `REQ-0001@v1`; `REQ-0001@v2` is preserved.
- Alternatively, `read_requirements(path)` accepts TXT (one requirement per line), JSON or JSONL files.
- The tool does **not** need a model, API key, training, network, DAMIR or ReqEval to run these checks.

## 3. Output contract — an actual example

For `REQ-0001@v1: The system shall allow users to reset their password.` the detector returns the following fields (reproduced from `VERIFIED_RUN.txt`/the verified JSON run):

```json
{
  "issue_id": "ISS-0001",
  "requirement_id": "REQ-0001@v1",
  "original_requirement_id": "R1",
  "issue_type": "missing_information",
  "rule_id": "PASSWORD_RESET_VERIFICATION",
  "evidence": {
    "quote": "reset their password",
    "start": 32,
    "end": 52,
    "verified": true
  },
  "explanation": "The password-reset requirement does not specify an identity-verification mechanism. Confirm whether that detail must be included in this requirement or elsewhere.",
  "clarification_question": "How should the system verify the user's identity before resetting a password (for example, a reset link or MFA)?",
  "source": "m1_rule_based_detector",
  "status": "needs_review"
}
```

The evidence offsets are Python string character slice indices (`text[start:end] == quote`); the end offset is exclusive. The issue status is a **review recommendation**, not a verified defect. One requirement can generate more than one issue.

## 4. Where it fits in the shared pipeline

```text
Step 1. Shared ingestion creates versioned requirements (id + text)
    ↓
Step 2. M1 missing-information detection (this module)
    ↓  potential issue records with quotes, explanations and questions
Step 3. M2 classifies/refines requirements and manages resolutions
    ↓
Step 4. Downstream traceability and design pipeline
```

The integration demo screenshot currently marks the password-reset issue as `reference_fixture (manual reference issue, not S1 model output)`. This detector can replace that **fixture** with an independently produced **rule-based** issue. Retain the exact `source` value; do **not** present the new issue as a learned RaAAR prediction.

**Minimal wiring:**

```python
from missing_information_detector import detect_missing_information

# `ingested` is the shared component's versioned input list.
# Example: [{"id": "REQ-0001@v1", "text": "..."}, ...]
new_issues = detect_missing_information(ingested)

for issue in new_issues:
    # Map to the team's common issue contract without losing existing fields.
    # Keep evidence.quote, start/end, explanation, clarification_question,
    # rule_id, status, and source for traceability and human review.
    print(issue["requirement_id"], issue["issue_type"], issue["evidence"]["quote"])
```

**Integration details to address:**

1. The generated `ISS-0001`, `ISS-0002`, ... IDs are **local to each invocation**. The integration must allocate unique pipeline-wide issue IDs when combining multiple detectors.
2. Do not insert the same missing-information issue twice if a manually authored reference fixture is still enabled. Keep the reference fixture only for comparison, or disable it when the live detector is active.
3. `clarification_question` is plain text. M2 may assign a separate `CQ-####` ID and attach it to the issue. The detector itself does not create question IDs, refined requirements or resolutions.
4. The `evidence` quote and offsets refer to the **exact input text**. If another component rewrites the requirement, preserve the original text/version and original offsets for auditability.
5. Most source formats are accepted; if the shared data uses other names, adapt `id`/`text` in the integration layer rather than rewriting the detector.
6. If one requirement has several issues, keep all of them; do not assume one issue per requirement.
7. Integration with the **anaphoric ambiguity** predictor is independent. This module does not run or evaluate RoBERTa/SpanBERT.

## 5. Supported checks — limited by design

| Rule ID | Potential missing detail |
| --- | --- |
| `PASSWORD_RESET_VERIFICATION` | Password reset without an explicit verification mechanism in the same requirement. |
| `NOTIFICATION_TRIGGER` | Notification/alert with no trigger. |
| `NOTIFICATION_RECIPIENT` | Notification/alert without an explicit recipient. |
| `NOTIFICATION_CHANNEL` | Notification/alert without an explicit channel. |
| `REPORT_RECIPIENT` | Sending/delivering a report without an explicit recipient. |

The rules are **heuristics, not project-wide completeness requirements**. The requirement may specify details elsewhere; an architect or analyst must decide whether the finding is actionable. Detection is limited to listed word patterns and does not imply full natural-language understanding.

## 6. Commands for the integration

Run inside the unzipped handoff directory:

```bash
python -m unittest -v test_missing_information_detector.py
python missing_information_detector.py --input requirements_demo.txt --output results/missing_information_issues.json
```

Expected from the archived example input and code, **verified in this handoff build**:

```text
Ran 9 tests ... OK
Requirements checked: 5
Potential missing-information issues: 4
```

The example detects one password-reset verification question, two possible notification omissions and one report recipient omission. These are controlled examples; do not report them as model precision/recall on DAMIR or ReqEval.

## 7. Acceptance checks before merging

- [ ] Unit tests run in the integration's environment.
- [ ] One or more issues flow from ingestion through M1 to M2.
- [ ] A requirement with no applicable rule produces no issue.
- [ ] IDs remain unique once records from multiple detectors are merged.
- [ ] Evidence offsets still match the original ingested text.
- [ ] Manual demonstration fixtures are not mistaken for live detector outputs.
- [ ] Human review is available for potential false-positive omissions.

## 8. What is still not implemented

- General detection of inconsistency, overlap or cross-requirement conflicts.
- LLM-based open-ended missing-information analysis.
- Automatic pronoun ambiguity inference in this module.
- End-to-end evaluation of the integrated team pipeline.

This handoff deliberately leaves the existing RaAAR research pipeline unchanged.
