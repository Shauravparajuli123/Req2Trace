"""ID creation and parsing (guide D.2, E.2).

Rules: IDs are never reused or renumbered; each component creates only its own prefixes; requirement links always
use the versioned form REQ-0001@v1. The original ID from the source document is kept as `source_id`.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

REQ_RE = re.compile(r"^(REQ-\d{4}(?:\.[a-z])?)(?:@v(\d+))?$")

# prefix -> zero-padded width (D.2)
WIDTH = {"REQ": 4, "ISS": 4, "EVD": 4, "CQ": 4, "RES": 4, "CHG": 4, "TL": 5, "UC": 2}


def versioned(requirement_id: str, version: int) -> str:
    """'REQ-0001', 1 -> 'REQ-0001@v1'."""
    assert REQ_RE.match(requirement_id) and "@" not in requirement_id, requirement_id
    return f"{requirement_id}@v{int(version)}"


def parse_versioned(ref: str) -> tuple[str, int]:
    """'REQ-0001@v2' -> ('REQ-0001', 2). Raises ValueError for an unversioned or malformed ID."""
    m = REQ_RE.match(ref)
    if not m or m.group(2) is None:
        raise ValueError(f"not a versioned requirement ID: {ref!r}")
    return m.group(1), int(m.group(2))


def classification_id(req_ref: str) -> str:
    parse_versioned(req_ref)
    return f"CLF-{req_ref}"


class IdIssuer:
    """Sequential IDs per prefix. With a path, counters persist in run/id_counters.json so later stages and
    re-runs never collide with IDs already issued."""

    def __init__(self, path: str | Path | None = None):
        self.path = Path(path) if path else None
        self.counters: dict[str, int] = {}
        if self.path and self.path.exists():
            self.counters = json.loads(self.path.read_text())

    def next(self, prefix: str) -> str:
        if prefix not in WIDTH:
            raise ValueError(f"unknown ID prefix {prefix!r}")
        self.counters[prefix] = self.counters.get(prefix, 0) + 1
        if self.path:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(self.counters, indent=1, sort_keys=True))
        return f"{prefix}-{self.counters[prefix]:0{WIDTH[prefix]}d}"


def assign_requirement_ids(raw: list[dict], issuer: IdIssuer, *, source_document: str | None = None,
                           created_at: str | None = None) -> tuple[list[dict], dict[str, str]]:
    """Ingest: raw [{'source_id': 'R1', 'text': ...}] -> (requirements.json items, id_map source_id -> REQ-xxxx).
    Text is stored as given apart from collapsing runs of whitespace; nothing else is cleaned."""
    items, id_map = [], {}
    for r in raw:
        sid = r.get("source_id")
        if sid is not None and sid in id_map:
            raise ValueError(f"duplicate source_id {sid!r}")
        rid = issuer.next("REQ")
        if sid is not None:
            id_map[sid] = rid
        items.append({"requirement_id": rid, "version": 1, "source_id": sid,
                      "source_document": r.get("source_document", source_document),
                      "text": " ".join(str(r["text"]).split()), "status": "active",
                      "created_at": r.get("created_at", created_at)})
    return items, id_map
