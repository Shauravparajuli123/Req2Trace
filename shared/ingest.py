"""Ingest: raw requirement lines -> requirements.json items with stable IDs (guide B.1, D.3)."""
from __future__ import annotations

import re
from pathlib import Path

from shared.ids import IdIssuer, assign_requirement_ids

LINE = re.compile(r"^\s*([^:#\s][^:]*?)\s*:\s*(.+?)\s*$")


def read_requirements_txt(path: str | Path) -> list[dict]:
    """'R1: text' lines -> [{'source_id': 'R1', 'text': ...}]. Blank lines and # comments are skipped; any other
    line without 'ID:' is an error (no silent fixes)."""
    out = []
    for n, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        m = LINE.match(line)
        if not m:
            raise ValueError(f"{path}:{n}: expected '<id>: <text>'")
        out.append({"source_id": m.group(1), "text": m.group(2)})
    return out


def ingest(path: str | Path, issuer: IdIssuer, *, created_at: str | None = None):
    return assign_requirement_ids(read_requirements_txt(path), issuer, source_document=Path(path).name,
                                  created_at=created_at)
