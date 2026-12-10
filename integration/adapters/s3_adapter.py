"""M3 adapter: trace links, coverage and change impact (guide C.3, D.10, D.15, D.16, E.3, E.4).

M3's component is the M3 DoCIT integration wrapper `external/s3_docit/docit_traceability_adapter.py`
(unchanged; its INTEGRATION_README.md is next to it). In its live mode it applies DoCIT Phase 1's no-context
TF-IDF ranking (DoCIT tokens, unigrams + bigrams, sublinear tf, English stop words, per-requirement min-max scaling)
to the requirement texts and the supplied code text, and returns candidate requirement -> code links for human review.
His original DoCIT Phase 1 code is kept unchanged in external/s3_docit/DoCIT_Phase_1/ (research artifact).

This file only converts between the shared run files and the M3 bundle format:

  shared run files                              the M3 bundle (integrate_bundle, mode "live")
  active versions REQ-0001@v2 (version 2)  ->   requirements[{requirement_id, revision, text}]
  code_skeletons.json + file text on disk  ->   code_skeletons[{artifact_id, file_path, content}]
  its link REQ@vN -> CODE "implemented_by"  ->   shared `traces_to`, method "embedding", status "candidate",
                                                created_by "S3" (in the shared contract implemented_by = class -> code)

coverage() applies the graph rules of guide E.3 to the valid links (additional: DoCIT has no coverage
module) and lists the M3 candidates next to every gap. change_impact() follows the links the change handler marked
`suspect` (E.4), scores the code files against the NEW text with the M3 live ranking, and adds its conservative
`needs_review` list (make_impact_reports). the M3 candidates are never validated automatically.
"""
from __future__ import annotations

import sys
from pathlib import Path

from shared.ids import IdIssuer
from shared.links import downstream, make_link

ROOT = Path(__file__).resolve().parents[2]
S3_DIR = ROOT / "external" / "s3_docit"
TOP_K, MIN_COSINE = 5, 0.05                    # the M3 defaults (README: integrate_bundle(..., top_k=5, min_cosine=0.05))
SUPPORT = ("realized_by", "traces_to")


def _ben():
    """the M3 adapter module, or an error string if it (or scikit-learn) is not available."""
    if str(S3_DIR) not in sys.path:
        sys.path.insert(0, str(S3_DIR))
    try:
        import sklearn  # noqa: F401  (its live mode needs scikit-learn and numpy)
        import docit_traceability_adapter as ben
        return ben
    except ImportError as e:
        return f"M3's adapter not available ({e}); install requirements-s3s4.txt"


def _code_records(artifacts: dict) -> list[dict]:
    """Code units with their file text (the M3 adapter only scores supplied content, it never reads paths)."""
    out = []
    for k in artifacts["code"]:
        p = Path((k.get("extensions") or {}).get("abs_path", ""))
        out.append({"artifact_id": k["code_id"], "artifact_type": "code", "language": k["language"],
                    "file_path": k["path"],
                    "content": p.read_text(encoding="utf-8", errors="replace") if p.is_file() else ""})
    return out


def _bundle(requirements: list[dict], artifacts: dict) -> dict:
    return {"requirements": [{"requirement_id": r["requirement_id"], "revision": r["version"], "text": r["text"]}
                             for r in requirements],
            "code_skeletons": _code_records(artifacts)}


def _run_ben(requirements: list[dict], artifacts: dict) -> tuple[list[dict], dict] | str:
    ben = _ben()
    if isinstance(ben, str):
        return ben
    out = ben.integrate_bundle(_bundle(requirements, artifacts), mode="live", top_k=TOP_K, min_cosine=MIN_COSINE)
    return [l for l in out["trace_links"] if str(l.get("trace_id", "")).startswith("DOCIT-")], \
        out["docit_traceability_report"]


def build_trace_links(requirements: list[dict], artifacts: dict, links: list[dict], *,
                      issuer: IdIssuer) -> list[dict]:
    """NEW inferred requirement -> code links from the M3 adapter (live mode), as shared `traces_to` candidates."""
    res = _run_ben(requirements, artifacts)
    if isinstance(res, str):
        return []
    proposed, _ = res
    explicit = {(l["source_id"], l["target_id"]) for l in links if l["method"] == "explicit"}
    return [make_link(issuer, p["source_id"], p["target_id"], "traces_to", method="embedding",
                      score=round(float(p["score"]), 4), status="candidate", created_by="S3",
                      extensions={**p.get("extensions", {}), "docit_trace_id": p["trace_id"],
                                  "docit_relation": p["relation"], "artifact_type": "code",
                                  "agrees_with_explicit_link": (p["source_id"], p["target_id"]) in explicit})
            for p in proposed]


def _support(requirements, artifacts, links):
    valid = [l for l in links if l["status"] == "valid"]
    active = {r["ref"] for r in requirements}
    into = lambda t, kinds: [l for l in valid if l["target_id"] == t and l["link_type"] in kinds]
    sup_uc = {u["use_case_id"] for u in artifacts["use_cases"]
              if any(l["source_id"] in active for l in into(u["use_case_id"], SUPPORT))}
    sup_cls = {c["class_id"] for c in artifacts["classes"]
               if any(l["source_id"] in sup_uc for l in into(c["class_id"], ("designed_by",)))
               or any(l["source_id"] in active for l in into(c["class_id"], ("traces_to",)))}
    sup_code = {k["code_id"] for k in artifacts["code"]
                if any(l["source_id"] in sup_cls for l in into(k["code_id"], ("implemented_by",)))
                or any(l["source_id"] in active for l in into(k["code_id"], ("traces_to",)))}
    return valid, active, sup_uc, sup_cls, sup_code


def _reach(valid, start):
    """Artifacts reachable from `start` over realized_by / designed_by / implemented_by / traces_to."""
    seen, frontier = set(), {start}
    while frontier:
        nxt = {l["target_id"] for l in valid if l["source_id"] in frontier
               and l["link_type"] in ("realized_by", "designed_by", "implemented_by", "traces_to")} - seen
        seen |= nxt
        frontier = nxt
    return seen


def coverage(requirements: list[dict], artifacts: dict, links: list[dict]) -> dict:
    """-> one coverage_report.json item (D.16), rules of guide E.3."""
    valid, active, sup_uc, sup_cls, sup_code = _support(requirements, artifacts, links)
    kinds = ([(u["use_case_id"], "use case") for u in artifacts["use_cases"]]
             + [(c["class_id"], "class") for c in artifacts["classes"]] + [(k["code_id"], "code") for k in artifacts["code"]])
    supported = sup_uc | sup_cls | sup_code
    reason = {"use case": "no realized_by/traces_to link from an active requirement version",
              "class": "no designed_by link from a supported use case and no traces_to link from an active requirement",
              "code": "no implemented_by link from a supported class"}
    unsupported = [{"artifact_id": a, "reason": reason[k]} for a, k in kinds if a not in supported]
    covered = sorted(r for r in active if any(l["source_id"] == r and l["link_type"] in SUPPORT for l in valid))
    cand = [l for l in links if l["created_by"] == "S3" and l["status"] == "candidate"]
    suggest = lambda pred: [{"source_id": l["source_id"], "target_id": l["target_id"], "score": l["score"],
                             "link_id": l["link_id"]} for l in cand if pred(l)]
    gaps_req = {r: suggest(lambda l, r=r: l["source_id"] == r) for r in sorted(active - set(covered))}
    gaps_art = {u["artifact_id"]: suggest(lambda l, a=u["artifact_id"]: l["target_id"] == a) for u in unsupported}
    checks = []
    explicit_only = [l for l in valid if l["created_by"] != "S3"]
    for r in sorted(active):          # is M3's best code file one that M4's explicit chain reaches?
        mine = sorted((l for l in cand if l["source_id"] == r), key=lambda l: -(l["score"] or 0))
        chain = {x for x in _reach(explicit_only, r) if x.startswith("CODE-")}
        if mine and chain:
            checks.append({"check": "s3_top_code_matches_s4_chain", "requirement_id": r,
                           "passed": mine[0]["target_id"] in chain,
                           "detail": f"S3 top code {mine[0]['target_id']} ({mine[0]['score']}); "
                                     f"S4 chain reaches {sorted(chain)}"})
    art_ids = {a for a, _ in kinds}
    broken = sorted({x for l in valid if l["link_type"] in ("realized_by", "designed_by", "implemented_by")
                     for x in ((l["target_id"],) if l["link_type"] == "realized_by" else (l["source_id"], l["target_id"]))
                     if x not in art_ids})
    checks.append({"check": "no_broken_references", "passed": not broken,
                   "detail": ", ".join(broken) if broken else None})
    frac = lambda a, b: round(a / b, 3) if b else None
    uc_with_cls = {l["source_id"] for l in valid if l["link_type"] == "designed_by"}
    cls_with_code = {l["source_id"] for l in valid if l["link_type"] == "implemented_by"}
    ben = _ben()
    return {"requirements_total": len(active), "requirements_covered": len(covered),
            "uncovered_requirements": sorted(active - set(covered)), "artifacts_total": len(kinds),
            "unsupported_artifacts": unsupported,
            "coverage": {"req_to_use_case": frac(len(covered), len(active)),
                         "use_case_to_class": frac(len(uc_with_cls & sup_uc), len(artifacts["use_cases"])),
                         "class_to_code": frac(len(cls_with_code & sup_cls), len(artifacts["classes"]))},
            "consistency_checks": checks,
            "extensions": {"rules": "guide E.3 over valid links (additional; DoCIT has no coverage module)",
                           "inferred_links": len(cand),
                           "inferred_links_note": ben if isinstance(ben, str) else
                           "M3 DoCIT adapter, live no-context TF-IDF over code files; candidates for human "
                           "review, not validated",
                           "suggested_links_for_uncovered_requirements": gaps_req,
                           "suggested_links_for_unsupported_artifacts": gaps_art}}


def change_impact(change: dict, links: list[dict], artifacts: dict, requirements: list[dict]) -> dict:
    """Requirement change (D.14 + links_marked_suspect) -> one change_impact.json item (D.15)."""
    rid, to_ver = change["requirement_id"], int(change["to_version"].rsplit("@v", 1)[1])
    new_req = [{"requirement_id": rid, "version": to_ver, "text": change["new_text"], "ref": change["to_version"]}]
    res = _run_ben(new_req, artifacts)
    scored = {} if isinstance(res, str) else {p["target_id"]: p for p in res[0]}
    types = {u["use_case_id"]: "use_case" for u in artifacts["use_cases"]}
    types.update({c["class_id"]: "class" for c in artifacts["classes"]})
    types.update({k["code_id"]: "code" for k in artifacts["code"]})
    impacted, seen = [], set()
    for l, path in downstream(links, change["from_version"], statuses=("suspect",)):
        t = l["target_id"]
        if t in types and t not in seen:
            seen.add(t)
            s = scored.get(t)
            how = {"use_case": "realizes the changed requirement", "class": "designs an impacted use case",
                   "code": "implements an impacted class"}[types[t]] if l["link_type"] != "traces_to" else \
                "traced directly to the changed requirement"
            impacted.append({"artifact_id": t, "artifact_type": types[t], "path": path,
                             "impact": "may_require_change",
                             "reason": how + (f"; similarity to the new text {s['score']:.2f} (M3)" if s else ""),
                             "score": round(float(s["score"]), 4) if s else None})
    impacted.sort(key=lambda x: (len(x["path"]), -(x["score"] or 0)))
    for t, s in sorted(scored.items(), key=lambda kv: -kv[1]["score"]):     # code the new text points to
        if t not in seen:
            impacted.append({"artifact_id": t, "artifact_type": "code", "path": [change["to_version"], t],
                             "impact": "may_require_change",
                             "reason": "not linked to the old version, but similar to the new text (M3 candidate)",
                             "score": round(float(s["score"]), 4)})
    ben = _ben()
    review = [] if isinstance(ben, str) else ben.make_impact_reports(
        {"trace_links": [{"source_id": l["source_id"], "target_id": l["target_id"]} for l in links],
         "changes": [{"change_id": change["change_id"], "requirement_id": rid,
                      "from_revision": int(change["from_version"].rsplit("@v", 1)[1])}]}, [])
    return {"change_id": change["change_id"], "impacted": impacted, "reclassification": None, "new_issues": [],
            "links_marked_suspect": change["links_marked_suspect"],
            "extensions": {"method": "suspect links downstream of the old version (E.4) + M3's live ranking "
                                     "of the new text; S1/S2 are not re-run on the new version here",
                           "m3_needs_review": review,
                           "m3": "ok" if not isinstance(res, str) else res}}
