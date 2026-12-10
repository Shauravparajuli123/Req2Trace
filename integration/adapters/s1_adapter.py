"""M1 adapter: RaAAR outputs -> shared issues.json + clarification_questions.json (guide C.1, D.4, D.8).

What M1's component does (from M1's documentation and the 2026-11-20 handoff in external/: archived
source, 30 real DAMIR records and 30 real rq12 prediction rows; tests/unit/test_s1_real_handoff.py):
RaAAR detects anaphoric ambiguity, one record per pronoun:
    {"id", "context", "pronoun", "position", "source", "candidates": [{"text", "label"}], "ambiguity_label"}
with model predictions saved as CSV rows in one of two formats:
    legacy  (run_raaar_pipeline.py input): prob_positive, predicted
    rq12    (rq12_train.py output):        score, predicted_binary
RaAAR has no detector for missing information, inconsistency, overlap or conflict and no question generator.

So this adapter:
  * converts saved RaAAR records + predictions into `ambiguity` issues (source_type `anaphoric_ambiguity`);
  * never uses `ambiguity_label` (benchmark gold) as a prediction;
  * reports every requirement it could not assess as a `not_assessed` diagnostic instead of inventing an issue;
  * adds clearly labelled manual reference issues (detected_by = "reference_fixture") when given, e.g. the R1
    missing-information issue of the guide's demo;
  * writes clarification questions from a template (method = "template"), or from the reference fixture.
Live RaAAR inference is not wired in: whether saved checkpoints exist is unknown (open question to M1).
"""
from __future__ import annotations

import re
from typing import Any

from shared.ids import IdIssuer, versioned
from shared.verify import make_evidence, norm

PRONOUNS = {"it", "its", "they", "them", "their", "theirs", "this", "that", "these", "those", "he", "she", "him",
            "her", "its", "hers", "itself", "themselves", "which"}
NOT_IMPLEMENTED = ["missing_information", "inconsistency", "overlap", "conflict", "untestable", "compound"]


# ---------------- RaAAR format handling ----------------
def normalise_prediction(row: dict[str, Any]) -> dict[str, Any]:
    """One saved prediction row (either RaAAR format) -> {'predicted': 0/1, 'score': float|None, 'format': ...}.
    Raises ValueError for an unknown format (no blind header renaming, guide S1 C.1.4)."""
    if "predicted_binary" in row:
        return {"predicted": int(row["predicted_binary"]), "score": _num(row.get("score")), "format": "rq12"}
    if "predicted" in row:
        return {"predicted": int(row["predicted"]), "score": _num(row.get("prob_positive")), "format": "legacy"}
    raise ValueError(f"unknown RaAAR prediction format, columns: {sorted(row)}")


def repair_text(s: str | None) -> str | None:
    """Undo UTF-8 text that was decoded as Windows-1252 (seen in DAMIR processed/*.jsonl: 'â€œ' for a curly quote).
    Returns the input unchanged if it does not look damaged or cannot be repaired cleanly."""
    if not s or not any(m in s for m in ("â€", "Ã", "Â")):
        return s
    try:
        raw = bytearray()
        for ch in s:
            try:
                raw += ch.encode("cp1252")
            except UnicodeEncodeError:
                raw += ch.encode("latin-1")  # bytes cp1252 leaves undefined (e.g. 0x9d) survive as U+0080-U+009F
        return raw.decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return s


def load_raaar(records_path, predictions_path=None) -> tuple[list[dict], dict[str, dict]]:
    """Read saved RaAAR files: records JSONL (prepare_data.py output) and an optional predictions CSV (legacy or
    rq12). Text fields are repaired with `repair_text`; predictions are keyed by record `id`. The CSV's `gold` column
    is kept in the row but never read by this adapter."""
    import csv
    import json
    from pathlib import Path
    recs = []
    for line in Path(records_path).read_text(encoding="utf-8").splitlines():
        if line.strip():
            r = json.loads(line)
            r["context"], r["pronoun"] = repair_text(r["context"]), repair_text(r["pronoun"])
            r["candidates"] = [{**c, "text": repair_text(c["text"])} for c in r.get("candidates", [])]
            recs.append(r)
    preds: dict[str, dict] = {}
    if predictions_path:
        with Path(predictions_path).open(encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
                normalise_prediction(row)  # fail early on an unknown format
                if row["id"] in preds:
                    raise ValueError(f"duplicate prediction for RaAAR id {row['id']} in {predictions_path}")
                preds[row["id"]] = row
    return recs, preds


def _num(x):
    try:
        return None if x is None or x == "" else float(x)
    except (TypeError, ValueError):
        return None


def pronoun_offsets(record: dict, text: str) -> tuple[int | None, int | None, str]:
    """Locate the record's pronoun in the requirement text and say which rule found it.

    Checked on 30 real DAMIR records (S1 handoff, 2026-11-20): `position` is a 0-based token index with punctuation
    as separate tokens (exact in 18/30). In the rest DAMIR's own tokenizer counted 2-11 tokens fewer (always fewer)
    around ".3", hyphens or quotes, so the nearest occurrence at or after `position` is the last resort. It was never
    a character offset in that sample; that rule is kept for other sources. ReqEval has position = null."""
    pron, pos = str(record["pronoun"]), record.get("position")
    try:
        p = int(pos)
    except (TypeError, ValueError):
        p = None
    pat = rf"\b{re.escape(pron)}\b"
    ptoks = list(re.finditer(r"\w+|[^\w\s]", text))
    if p is not None:
        if 0 <= p < len(ptoks) and ptoks[p].group(0).lower() == pron.lower():
            return ptoks[p].start(), ptoks[p].end(), "token_index"
        seg = text[p:p + len(pron)]
        if seg.lower() == pron.lower() and not _is_word_char(text, p - 1) and not _is_word_char(text, p + len(pron)):
            return p, p + len(pron), "char_offset"
        toks = list(re.finditer(r"\S+", text))
        if 0 <= p < len(toks):
            m = re.search(pat, toks[p].group(0), flags=re.IGNORECASE)
            if m:
                s = toks[p].start() + m.start()
                return s, s + len(pron), "token_index_whitespace"
    hits = [m.start() for m in re.finditer(pat, text, flags=re.IGNORECASE)]
    if len(hits) == 1:
        return hits[0], hits[0] + len(pron), "unique_match"
    if p is not None and hits:
        idx = [i for i, t in enumerate(ptoks) if t.group(0).lower() == pron.lower()]
        after = [i for i in idx if i >= p]
        if after:  # DAMIR's count was never higher than ours, so only occurrences at or after p qualify
            t = ptoks[min(after)]
            return t.start(), t.end(), "token_index_nearest"
    return None, None, "unknown"


def _is_word_char(text, i):
    return 0 <= i < len(text) and (text[i].isalnum() or text[i] == "_")


def has_pronoun(text: str) -> list[str]:
    return [w for w in re.findall(r"[a-z]+", text.lower()) if w in PRONOUNS]


# ---------------- main entry point ----------------
def detect_issues(requirements: list[dict], *, issuer: IdIssuer,
                  raaar_records: list[dict] | None = None,
                  raaar_predictions: dict[str, dict] | None = None,
                  reference_issues: list[dict] | None = None,
                  detector_covers: list[str] | None = None,
                  detector_issues: list[dict] | None = None) -> dict:
    """Shared adapter function (guide C.1 row 5). Returns
    {"issues": [...], "clarification_questions": [...], "diagnostics": [...]}.

    requirements      active requirements.json items
    raaar_records     RaAAR pronoun records; matched to a requirement by `requirement_id` (versioned ref) if the
                      record has one, else by identical normalised text (`context`)
    raaar_predictions RaAAR record id -> saved prediction row (legacy or rq12 format)
    reference_issues  manual fixture issues keyed by `source_id` (data/demo/reference_issues.json)
    detector_issues   output of M1's detectors (integration/adapters/s1_detectors.py); None = not run
    detector_covers   issue types those detectors cover (s1_detectors.COVERS); None = all; the rest is reported
                      as `not_implemented`
    """
    raaar_records, raaar_predictions = raaar_records or [], raaar_predictions or {}
    refs_by_source: dict[str, list[dict]] = {}
    for r in reference_issues or []:
        refs_by_source.setdefault(r["source_id"], []).append(r)

    issues, questions = [], []
    detectors_on = detector_issues is not None
    if not detectors_on:
        diagnostics = [{"component": "S1", "requirement_id": None, "status": "not_implemented",
                        "message": "RaAAR detects anaphoric ambiguity only; no S1 detector exists for "
                                   + ", ".join(NOT_IMPLEMENTED) + "."}]
    else:
        uncovered = [t for t in NOT_IMPLEMENTED if detector_covers is not None and t not in detector_covers]
        diagnostics = [{"component": "S1", "requirement_id": None, "status": "not_implemented",
                        "message": "S1 detectors cover " + ", ".join(detector_covers) + " only; no S1 detector "
                                   "exists for " + ", ".join(uncovered) + "."}] if uncovered else []
    for req in requirements:
        if req.get("status", "active") != "active":
            continue
        ref, text = versioned(req["requirement_id"], req["version"]), req["text"]
        recs = [r for r in raaar_records
                if r.get("requirement_id") == ref or (not r.get("requirement_id") and norm(r["context"]) == norm(text))]
        prons = has_pronoun(text) if not recs else []
        if not recs and (prons or not detectors_on):  # pronoun ambiguity is RaAAR's job, even when detectors run
            diagnostics.append({"component": "S1", "requirement_id": ref, "status": "not_assessed", "message":
                                (f"contains pronoun(s) {sorted(set(prons))} but no saved RaAAR prediction for it"
                                 if prons else "no pronoun, so RaAAR anaphora detection does not apply")})
        for rec in recs:
            pred_row = raaar_predictions.get(rec["id"])
            if pred_row is None:
                diagnostics.append({"component": "S1", "requirement_id": ref, "status": "not_assessed",
                                    "message": f"RaAAR record {rec['id']} has no saved prediction; gold label not used"})
                continue
            pred = normalise_prediction(pred_row)
            if pred["predicted"] != 1:
                continue  # assessed, nothing found
            issue, q = _anaphora_issue(rec, pred, ref, text, issuer)
            issues.append(issue); questions.append(q)
        for fx in refs_by_source.get(req.get("source_id"), []):
            issue, q = _reference_issue(fx, ref, text, issuer)
            issues.append(issue)
            if q:
                questions.append(q)
    if detectors_on:
        di, dq, dd = convert_detector_issues(detector_issues, [r for r in requirements
                                                               if r.get("status", "active") == "active"],
                                             issuer=issuer)
        issues += di; questions += dq; diagnostics += dd
    return {"issues": issues, "clarification_questions": questions, "diagnostics": diagnostics}


def _anaphora_issue(rec, pred, ref, text, issuer):
    iid, qid = issuer.next("ISS"), issuer.next("CQ")
    s, e, conv = pronoun_offsets(rec, text)
    pron = rec["pronoun"]
    ev = make_evidence(issuer.next("EVD"), ref, text[s:e] if s is not None else pron, text)
    if s is not None:
        ev["char_start"], ev["char_end"] = s, e  # keep RaAAR's own location, not just the first match
        ev["verified"] = norm(text[s:e]) == norm(pron)
    cands = [c["text"] for c in rec.get("candidates", [])]
    cand_txt = ", ".join(f'"{c}"' for c in cands) if cands else "no listed candidates"
    issue = {"issue_id": iid, "requirement_ids": [ref], "issue_type": "ambiguity",
             "source_type": "anaphoric_ambiguity", "category": None, "quality_attribute": None,
             "severity": None, "evidence": [ev],
             "explanation": f'The pronoun "{pron}" could refer to more than one noun ({cand_txt}).',
             "detected_by": "S1", "method": f"RaAAR ({pred['format']} prediction file)", "status": "proposed",
             "confidence": None, "clarification_question_ids": [qid],
             "extensions": {"raaar_id": rec["id"], "source": rec.get("source"), "pronoun": pron,
                            "position": rec.get("position"), "position_convention": conv,
                            "candidates": rec.get("candidates", []), "model_score": pred["score"],
                            "model_score_note": "uncalibrated RaAAR detector score, not a probability"}}
    q = {"question_id": qid, "issue_id": iid, "requirement_id": ref,
         "question": f'In "{text}", what does "{pron}" refer to' + (f" ({cand_txt})?" if cands else "?"),
         "target_role": "requirements_author", "answer": None, "status": "open", "method": "template"}
    return issue, q


TYPES = ["ambiguity", "missing_information", "inconsistency", "overlap", "conflict", "untestable", "compound", "other"]
QUESTION_ROLE = {"missing_information": "product_owner", "conflict": "product_owner", "overlap": "requirements_author"}


def convert_detector_issues(raw: list[dict], requirements: list[dict], *, issuer: IdIssuer,
                            detected_by: str = "S1") -> tuple[list[dict], list[dict], list[dict]]:
    """M1 detector output (format in integration/adapters/s1_detectors.py) -> shared issues, questions and
    diagnostics. Every quote is located and checked with shared/verify.py; an issue with an unknown requirement or a
    quote that is not in the text is dropped and reported as a 'warning' diagnostic, never silently fixed."""
    text = {versioned(r["requirement_id"], r["version"]): r["text"] for r in requirements}
    issues, questions, diags = [], [], []
    for n, r in enumerate(raw, 1):
        label = f"detector issue #{n} ({r.get('issue_type')}, {r.get('method')})"
        refs = list(r.get("requirement_ids") or [])
        problem = None
        if r.get("issue_type") not in TYPES:
            problem = f"unknown issue_type {r.get('issue_type')!r}"
        elif not refs or any(x not in text for x in refs):
            problem = f"unknown requirement id in {refs}"
        elif not r.get("quotes"):
            problem = "no quote given"
        elif not r.get("explanation"):
            problem = "no explanation given"
        elif any(q.get("requirement_id") not in refs for q in r["quotes"]):
            problem = "a quote names a requirement that is not in requirement_ids"
        if problem is None:
            ev = [make_evidence("EVD-0000", q["requirement_id"], q["quote"], text[q["requirement_id"]])
                  for q in r["quotes"]]
            bad = [e["quote"] for e in ev if not e["verified"]]
            if bad:
                problem = f"quote(s) not found in the requirement text: {bad}"
        if problem:
            diags.append({"component": "S1", "requirement_id": refs[0] if refs else None, "status": "warning",
                          "message": f"{label} dropped: {problem}"})
            continue
        iid = issuer.next("ISS")
        for e in ev:
            e["evidence_id"] = issuer.next("EVD")
        qid = issuer.next("CQ") if r.get("question") else None
        ext = dict(r.get("extensions") or {})
        if r.get("missing_item"):
            ext["missing_item"] = r["missing_item"]
        issues.append({"issue_id": iid, "requirement_ids": refs, "issue_type": r["issue_type"],
                       "source_type": r.get("source_type") or r["issue_type"], "category": None,
                       "quality_attribute": None, "severity": r.get("severity"), "evidence": ev,
                       "explanation": r["explanation"], "detected_by": detected_by, "method": r.get("method"),
                       "status": "proposed", "confidence": r.get("confidence"),
                       "clarification_question_ids": [qid] if qid else [], "extensions": ext})
        if qid:
            questions.append({"question_id": qid, "issue_id": iid, "requirement_id": refs[0],
                              "question": r["question"], "target_role": QUESTION_ROLE.get(r["issue_type"],
                                                                                          "requirements_author"),
                              "answer": None, "status": "open", "method": r.get("method")})
    return issues, questions, diags


def _reference_issue(fx, ref, text, issuer):
    iid = issuer.next("ISS")
    ev = make_evidence(issuer.next("EVD"), ref, fx["quote"], text)
    qid = issuer.next("CQ") if fx.get("question") else None
    issue = {"issue_id": iid, "requirement_ids": [ref], "issue_type": fx["issue_type"],
             "source_type": fx.get("source_type", fx["issue_type"]), "category": None, "quality_attribute": None,
             "severity": fx.get("severity"), "evidence": [ev], "explanation": fx["explanation"],
             "detected_by": "reference_fixture", "method": "manual reference issue, not S1 model output",
             "status": "proposed", "confidence": None, "clarification_question_ids": [qid] if qid else [],
             "extensions": {k: fx[k] for k in ("missing_item",) if k in fx}}
    q = ({"question_id": qid, "issue_id": iid, "requirement_id": ref, "question": fx["question"],
          "target_role": fx.get("target_role"), "answer": None, "status": "open",
          "method": "manual reference"} if qid else None)
    return issue, q
