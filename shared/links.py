"""Trace links (guide D.10, E.1): rebuild the explicit edges from the references objects already carry.

Objects store their own references (issue.requirement_ids, resolution.issue_id, use_case.derived_from, ...). After
each stage `update_links` turns them into trace_links.json edges with method 'explicit'. Existing links keep their
ID and status (IDs are never reused); only edges not yet present are added. S3 adds its own inferred links
(`traces_to`, method 'embedding' or 'rule') with `add_links`.
"""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from shared.ids import IdIssuer, versioned
from shared.io import write_items
from shared.state import load, classes

REQ_PREFIX = "REQ-"


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def explicit_edges(run_dir: str | Path) -> list[tuple[str, str, str, str]]:
    """(source_id, target_id, link_type, created_by) for every reference stored inside the run's objects."""
    e = []
    for iss in load(run_dir, "issues"):
        by = iss.get("detected_by") or "S1"
        for r in iss["requirement_ids"]:
            e.append((r, iss["issue_id"], "has_issue", by))
        for ev in iss.get("evidence", []):
            e.append((iss["issue_id"], ev["evidence_id"], "has_evidence", by))
        for q in iss.get("clarification_question_ids", []):
            e.append((iss["issue_id"], q, "asks", by))
    for c in load(run_dir, "classifications"):
        e.append((c["requirement_id"], c["classification_id"], "classified_as", "S2"))
    for r in load(run_dir, "resolutions"):
        e.append((r["issue_id"], r["resolution_id"], "resolved_by", "S2"))
    for r in load(run_dir, "refined_requirements"):
        by = "change_handler" if r["change_reason"] == "change_request" else "S2"
        e.append((r["previous_version"], versioned(r["requirement_id"], r["version"]), "refined_to", by))
    for u in load(run_dir, "use_cases"):
        for r in u["derived_from"]:
            e.append((r, u["use_case_id"], "realized_by", "S4"))
    for c in classes(run_dir):
        for s in c["derived_from"]:
            e.append((s, c["class_id"], "designed_by" if s.startswith("UC-") else "traces_to", "S4"))
    for code in load(run_dir, "code_skeletons"):
        for k in code["implements"]:
            e.append((k, code["code_id"], "implemented_by", "S4"))
        for s in code["derived_from"]:
            if s.startswith(REQ_PREFIX):
                e.append((s, code["code_id"], "traces_to", "S4"))
    return list(dict.fromkeys(e))


def make_link(issuer: IdIssuer, source_id: str, target_id: str, link_type: str, *, method: str = "explicit",
              score: float | None = None, status: str = "valid", created_by: str, extensions: dict | None = None) -> dict:
    link = {"link_id": issuer.next("TL"), "source_id": source_id, "target_id": target_id, "link_type": link_type,
            "method": method, "score": score, "status": status, "created_by": created_by, "created_at": _now()}
    if extensions:
        link["extensions"] = extensions
    return link


def add_links(run_dir: str | Path, new_links: list[dict], *, run_id: str, generated_by: str) -> list[dict]:
    """Append links (e.g. S3's inferred ones) to trace_links.json; a link whose (source, target, type, method)
    already exists is skipped. Returns the full list written."""
    links = load(run_dir, "trace_links")
    have = {(l["source_id"], l["target_id"], l["link_type"], l["method"]) for l in links}
    for l in new_links:
        key = (l["source_id"], l["target_id"], l["link_type"], l["method"])
        if key not in have:
            links.append(l); have.add(key)
    write_items(run_dir, "trace_links", links, run_id=run_id, generated_by=generated_by)
    return links


def update_links(run_dir: str | Path, issuer: IdIssuer, *, run_id: str) -> list[dict]:
    """Add explicit links for every stored reference that has no explicit link yet; write trace_links.json."""
    have = {(l["source_id"], l["target_id"], l["link_type"]) for l in load(run_dir, "trace_links")
            if l["method"] == "explicit"}
    new = [make_link(issuer, s, t, lt, created_by=by) for s, t, lt, by in explicit_edges(run_dir)
           if (s, t, lt) not in have]
    return add_links(run_dir, new, run_id=run_id, generated_by="shared.links")


DOWNSTREAM = ("realized_by", "designed_by", "implemented_by", "traces_to")


def downstream(links: list[dict], start: str, *, statuses=("valid", "candidate", "suspect")) -> list[tuple[dict, list[str]]]:
    """Follow realized_by / designed_by / implemented_by / traces_to links from `start` (breadth first).
    Returns (link, path) pairs, path = IDs from `start` to the link's target."""
    out, seen, frontier = [], {start}, [(start, [start])]
    while frontier:
        nxt = []
        for node, path in frontier:
            for l in links:
                if l["source_id"] == node and l["link_type"] in DOWNSTREAM and l["status"] in statuses:
                    out.append((l, path + [l["target_id"]]))
                    if l["target_id"] not in seen:
                        seen.add(l["target_id"]); nxt.append((l["target_id"], path + [l["target_id"]]))
        frontier = nxt
    return out
