"""Change handler (guide D.14, E.4): a new text for a requirement creates a new version, the old one is kept as
superseded, a CHG item is written, and every link reachable downstream from the old version is marked 'suspect'.
Nothing is deleted. S3's change_impact then explains which artifacts are affected.
"""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from shared.ids import IdIssuer, versioned
from shared.io import write_items
from shared.links import downstream
from shared.state import active_versions, load


def apply_change(run_dir: str | Path, requirement_id: str, new_text: str, *, issuer: IdIssuer, run_id: str,
                 diff_summary: str | None = None) -> dict:
    """Returns {'change': CHG item, 'new_version': ref, 'old_version': ref, 'links_marked_suspect': [TL ids]}."""
    run_dir = Path(run_dir)
    cur = [r for r in active_versions(run_dir) if r["requirement_id"] == requirement_id]
    if len(cur) != 1:
        raise ValueError(f"{requirement_id}: expected exactly one active version, found {len(cur)}")
    old = cur[0]
    new_ref = versioned(requirement_id, old["version"] + 1)
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")

    # old version -> superseded (in whichever file holds it); new version appended to refined_requirements
    for kind in ("requirements", "refined_requirements"):
        items = load(run_dir, kind)
        hit = [i for i in items if i["requirement_id"] == requirement_id and i["version"] == old["version"]]
        if hit:
            hit[0]["status"] = "superseded"
            write_items(run_dir, kind, items, run_id=run_id, generated_by="change_handler")
    refined = load(run_dir, "refined_requirements")
    refined.append({"requirement_id": requirement_id, "version": old["version"] + 1, "previous_version": old["ref"],
                    "text": new_text, "applied_resolution_ids": [], "change_reason": "change_request",
                    "classification_id": None, "status": "active"})
    write_items(run_dir, "refined_requirements", refined, run_id=run_id, generated_by="change_handler")

    change = {"change_id": issuer.next("CHG"), "requirement_id": requirement_id, "from_version": old["ref"],
              "to_version": new_ref, "change_type": "modified", "old_text": old["text"], "new_text": new_text,
              "diff_summary": diff_summary, "created_at": now}
    write_items(run_dir, "requirement_changes", load(run_dir, "requirement_changes") + [change], run_id=run_id,
                generated_by="change_handler")

    links = load(run_dir, "trace_links")
    suspect = {l["link_id"] for l, _ in downstream(links, old["ref"], statuses=("valid", "candidate"))}
    for l in links:
        if l["link_id"] in suspect:
            l["status"] = "suspect"
    if links:
        write_items(run_dir, "trace_links", links, run_id=run_id, generated_by="change_handler")
    return {"change": change, "new_version": new_ref, "old_version": old["ref"],
            "links_marked_suspect": sorted(suspect)}
