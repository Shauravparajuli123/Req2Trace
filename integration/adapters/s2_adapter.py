"""M2 adapter: EVIDENT-RC -> classifications.json; issue classification, resolutions and refined
requirements (guide C.2.4 to C.2.6, D.5 to D.9). EVIDENT-RC itself is not modified.

classify_requirements  runs EVIDENT-RC through s2_runner.py in M2's environment, or reads a cached run
classify_issues        maps issue_type -> shared category (D.5) and attaches a quality attribute
propose_resolutions    one template resolution per issue (D.7 table)
refine_requirements    applies resolutions as a new requirement version (D.9); never edits the old version
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
import subprocess
import tempfile
from pathlib import Path

from shared.ids import IdIssuer, classification_id, parse_versioned, versioned
from shared.verify import make_evidence

ROOT = Path(__file__).resolve().parents[2]
S2_DIR = Path(os.environ.get("EVIDENT_RC_DIR", ROOT.parent / "EvidentRC" / "c2"))
S2_PYTHON = os.environ.get("EVIDENT_RC_PYTHON", str(S2_DIR / ".venv" / "bin" / "python"))
RUNNER = Path(__file__).with_name("s2_runner.py")

CATEGORIES = ["ambiguity", "missing_information", "inconsistency", "overlap", "conflict", "untestable", "compound",
              "other"]
ATTRIBUTES = ["Usability", "Performance", "Security", "Operational", "Reliability", "Maintainability", "Legal"]


class CacheMiss(RuntimeError):
    pass


# ---------------- requirement classification ----------------
def _cache_key(items, settings):
    blob = json.dumps({"items": items, **settings}, sort_keys=True)
    return hashlib.sha256(blob.encode()).hexdigest()[:12]


def run_evident(requirements: list[dict], *, model: str, n: int = 5, k: int = 8, tau: float = 0.6, seed: int = 42,
                prompt: str = "v4", quant: str = "none", cache_dir: str | Path | None = None,
                live: bool = True) -> tuple[list[dict], dict]:
    """Raw EVIDENT-RC records + run metadata. A cached run is reused when the requirement versions, texts and all
    settings match exactly; otherwise EVIDENT-RC is run (unless live=False, which raises CacheMiss)."""
    items = [{"req_id": versioned(r["requirement_id"], r["version"]), "text": r["text"]} for r in requirements]
    settings = {"model": model, "n": n, "k": k, "tau": tau, "seed": seed, "prompt": prompt, "quant": quant}
    key = _cache_key(items, settings)
    run_dir = Path(cache_dir) / f"s2_{key}" if cache_dir else Path(tempfile.mkdtemp(prefix="s2_"))
    rec_file, meta_file = run_dir / "INPUT.jsonl", run_dir / "run_meta.json"
    if not (rec_file.exists() and meta_file.exists()):
        if not live:
            raise CacheMiss(f"no cached S2 run for this input and settings (looked for {run_dir})")
        run_dir.mkdir(parents=True, exist_ok=True)
        (run_dir / "items.json").write_text(json.dumps(items, indent=1))
        cmd = [S2_PYTHON, str(RUNNER), "--s2-dir", str(S2_DIR), "--items", str(run_dir / "items.json"),
               "--out", str(run_dir), "--model", model, "--n", str(n), "--k", str(k), "--tau", str(tau),
               "--seed", str(seed), "--prompt", prompt, "--quant", quant]
        res = subprocess.run(cmd, capture_output=True, text=True)
        (run_dir / "runner.log").write_text(res.stdout + "\n--- stderr ---\n" + res.stderr)
        if res.returncode != 0:
            raise RuntimeError(f"S2 runner failed (exit {res.returncode}); see {run_dir / 'runner.log'}")
    recs = [json.loads(l) for l in rec_file.read_text().splitlines() if l.strip()]
    meta = {**json.loads(meta_file.read_text()), "cache_key": key, "run_dir": str(run_dir)}
    got = [r["req_id"] for r in recs]
    if got != [i["req_id"] for i in items]:
        raise RuntimeError(f"S2 records {got} do not match the requested requirements")
    return recs, meta


def to_classification(rec: dict, text: str, meta: dict, issuer: IdIssuer) -> dict:
    """One EVIDENT-RC record -> shared classification (mapping table C.2.4). The placeholder `gold` is dropped."""
    ref = rec["req_id"]
    prov = {k: meta.get(k) for k in ("component", "method", "model", "prompt", "prompt_hash", "n", "k",
                                     "temperature", "seed", "quant", "device", "cache_key")}
    base = {"classification_id": classification_id(ref), "requirement_id": ref, "is_constraint": None,
            "confidence": rec["confidence"], "samples_verified": rec["samples_verified"], "provenance": prov}
    if rec["F"] is None:  # no sample passed verification
        return {**base, "is_functional": None, "is_quality": None, "category": "unclassified",
                "quality_attribute": None, "evidence": [], "explanation": None, "needs_review": True}
    f, q = bool(rec["F"]["label"]), bool(rec["Q"]["label"])
    evidence = [make_evidence(issuer.next("EVD"), ref, rec[a]["span"], text, aspect=a)
                for a, on in (("F", f), ("Q", q)) if on]
    category = {(True, False): "functional", (False, True): "quality", (True, True): "mixed",
                (False, False): "other"}[(f, q)]
    return {**base, "is_functional": f, "is_quality": q, "category": category,
            "quality_attribute": rec["attribute"] if q else None, "evidence": evidence,
            "explanation": rec["explanation"], "needs_review": bool(rec["needs_review"])}


def classify_requirements(requirements: list[dict], *, model: str, n: int = 5, k: int = 8, tau: float = 0.6,
                          cache_dir: str | None = None, seed: int = 42, prompt: str = "v4", quant: str = "none",
                          issuer: IdIssuer | None = None, live: bool = True) -> list[dict]:
    """Guide C.2.6. Returns classifications.json items in requirement order."""
    issuer = issuer or IdIssuer()
    active = [r for r in requirements if r.get("status", "active") == "active"]
    recs, meta = run_evident(active, model=model, n=n, k=k, tau=tau, seed=seed, prompt=prompt, quant=quant,
                             cache_dir=cache_dir, live=live)
    return [to_classification(rec, r["text"], meta, issuer) for rec, r in zip(recs, active)]


# ---------------- issue classification ----------------
# Small keyword lexicon, used only when the requirement's own classification gives no quality attribute.
KEYWORDS = {
    "Security": ["password", "identity", "authenticat", "login", "log in", "mfa", "access", "permission",
                 "authoriz", "authoris", "encrypt", "privacy", "verify the user"],
    "Performance": ["response time", "seconds", "minutes", "fast", "quick", "throughput", "latency", "load"],
    "Usability": ["easy", "user-friendly", "intuitive", "learn", "look and feel"],
    "Reliability": ["availab", "uptime", "recover", "backup", "failure", "fault"],
    "Legal": ["law", "regulation", "comply", "compliance", "gdpr", "licen"],
    "Operational": ["platform", "browser", "operating system", "interface with", "deploy"],
    "Maintainability": ["maintain", "modular", "portab"],
}


def keyword_attribute(issue: dict) -> str | None:
    blob = " ".join([issue.get("explanation") or "", issue.get("extensions", {}).get("missing_item") or "",
                     *[e["quote"] for e in issue.get("evidence", [])]]).lower()
    scores = {a: sum(blob.count(w) for w in ws) for a, ws in KEYWORDS.items()}
    best = max(scores, key=lambda a: scores[a])
    return best if scores[best] > 0 else None


def classify_issues(issues: list[dict], classifications: list[dict]) -> list[dict]:
    """Guide C.2.3: shared category (D.5) from issue_type (unknown -> 'other', S1 label kept in source_type);
    quality attribute from the requirement's classification when it is Q, else from the keyword rule.
    Returns new dicts; the input issues are not changed."""
    clf = {c["requirement_id"]: c for c in classifications}
    out = []
    for iss in issues:
        iss = copy.deepcopy(iss)
        iss["category"] = iss["issue_type"] if iss["issue_type"] in CATEGORIES else "other"
        attrs = [clf[r]["quality_attribute"] for r in iss["requirement_ids"]
                 if r in clf and clf[r]["is_quality"] and clf[r]["quality_attribute"]]
        if attrs:
            iss["quality_attribute"], iss["quality_attribute_source"] = attrs[0], "classification"
        else:
            kw = keyword_attribute(iss)
            iss["quality_attribute"], iss["quality_attribute_source"] = kw, ("keyword_rule" if kw else None)
        out.append(iss)
    return out


# ---------------- resolutions ----------------
def propose_resolutions(issues: list[dict], requirements: list[dict], *,
                        clarification_questions: list[dict] | None = None,
                        issuer: IdIssuer | None = None) -> list[dict]:
    """Guide D.7 default templates, one resolution per issue. Text changes are only appended sentences, recorded
    in `edit`, so several resolutions on one requirement can be combined by refine_requirements()."""
    issuer = issuer or IdIssuer()
    text = {versioned(r["requirement_id"], r["version"]): r["text"] for r in requirements}
    cq = {q["issue_id"]: q for q in clarification_questions or []}
    out = []
    for iss in issues:
        cat = iss.get("category") or (iss["issue_type"] if iss["issue_type"] in CATEGORIES else "other")
        ref = iss["requirement_ids"][0]
        quote = iss["evidence"][0]["quote"] if iss.get("evidence") else None
        q = cq.get(iss["issue_id"])
        qid = q["question_id"] if q else None
        refs = " and ".join(iss["requirement_ids"])
        rtype, rationale, proposed, edit, status = None, None, None, None, "needs_stakeholder"
        if cat == "missing_information":
            item = iss.get("extensions", {}).get("missing_item") or "the missing detail"
            rationale = f'Specify {item} for "{quote}".'
            if q and q.get("answer"):
                sentence = f"{item[0].upper()}{item[1:]} shall be: {q['answer'].rstrip('.')}."
            else:
                sentence = f"{item[0].upper()}{item[1:]} shall be specified (TBD{', see ' + qid if qid else ''})."
            rtype, edit, status = "add_detail", {"op": "append", "text": sentence}, "proposed"
            proposed = f"{text[ref]} {sentence}"
        elif cat == "ambiguity":
            rtype = "rephrase"
            if iss.get("source_type") == "anaphoric_ambiguity":
                cands = [c["text"] for c in iss.get("extensions", {}).get("candidates", [])]
                rationale = (f'Replace "{quote}" with the noun it refers to'
                             + (f" ({', '.join(cands)})." if cands else "."))
            else:
                rationale = f'Replace "{quote}" with a measurable statement.'
        elif cat == "untestable":
            rtype, rationale = "add_measure", f'Add a measurable criterion for "{quote}".'
        elif cat == "inconsistency":
            terms = iss.get("extensions", {}).get("terms") or [e["quote"] for e in iss.get("evidence", [])]
            rtype, rationale = "rephrase", f"Use one term for {', '.join(map(repr, terms))}."
        elif cat == "overlap":
            rtype, rationale = "merge", f"Merge {refs} into one requirement."
        elif cat == "conflict":
            rtype, rationale = "resolve_conflict", f"Decide which of {refs.replace(' and ', ' / ')} holds; record the decision."
        elif cat == "compound":
            rtype, rationale = "split", "Split into one requirement per action."
        else:
            rtype = "ask_stakeholder" if qid else "rephrase"
            rationale = f"Review with the stakeholder: {iss['explanation']}"
        out.append({"resolution_id": issuer.next("RES"), "issue_id": iss["issue_id"], "requirement_id": ref,
                    "resolution_type": rtype, "proposed_text": proposed, "rationale": rationale,
                    "method": "template", "status": status, "approved_by": None,
                    "clarification_question_id": qid, "confidence": None, "edit": edit})
    return out


def refine_requirements(requirements: list[dict], resolutions: list[dict],
                        accepted_ids: set[str] | None = None) -> list[dict]:
    """Guide C.2.6 / D.9. Each requirement version with applicable resolutions gets ONE new version that applies
    all of them. accepted_ids=None applies every resolution that has an edit (demo default, K.2: resolution status
    stays 'proposed' so viewers see it was not approved by a person). Old versions are not touched here; use
    supersede() to mark them."""
    by_ref: dict[str, list[dict]] = {}
    for res in resolutions:
        if res.get("edit") and (accepted_ids is None or res["resolution_id"] in accepted_ids):
            by_ref.setdefault(res["requirement_id"], []).append(res)
    out = []
    for r in requirements:
        ref = versioned(r["requirement_id"], r["version"])
        if ref not in by_ref or r.get("status", "active") != "active":
            continue
        new_text = r["text"]
        for res in by_ref[ref]:
            if res["edit"]["op"] != "append":
                raise ValueError(f"unsupported edit op {res['edit']['op']!r} in {res['resolution_id']}")
            new_text = f"{new_text} {res['edit']['text']}"
        out.append({"requirement_id": r["requirement_id"], "version": r["version"] + 1, "previous_version": ref,
                    "text": new_text, "applied_resolution_ids": [x["resolution_id"] for x in by_ref[ref]],
                    "change_reason": "refinement", "classification_id": None, "status": "active"})
    return out


def supersede(requirements: list[dict], refined: list[dict]) -> list[dict]:
    """Copy of requirements with every refined-from version marked 'superseded' (nothing is deleted, E.4)."""
    old = {parse_versioned(x["previous_version"]) for x in refined}
    return [{**r, "status": "superseded"} if (r["requirement_id"], r["version"]) in old else dict(r)
            for r in requirements]
