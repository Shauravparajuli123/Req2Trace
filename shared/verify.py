"""Quote-is-substring check, one rule for every component (guide D.1, D.4, H.3).

The rule is EVIDENT-RC's V1 substring rule (M2, `evident.norm`): lower-case and collapse whitespace on both
sides, then the quote must be a substring of the requirement text. Character offsets, when given, must point at
the same words in the original (un-normalised) text. Content rules that are specific to S2's classifier (span not the
whole sentence, at least one content word, maximum length) stay inside S2 and are not applied to other components.
"""
from __future__ import annotations

import re


def norm(s: str) -> str:
    """Identical to EVIDENT-RC `evident.norm` (tested in tests/unit/test_shared.py)."""
    return " ".join(str(s).lower().split())


def quote_in_text(quote: str | None, text: str) -> bool:
    return bool(quote) and bool(norm(quote)) and norm(quote) in norm(text)


def locate(quote: str, text: str) -> tuple[int, int] | None:
    """First (start, end) Python slice of `quote` in `text`, ignoring case and allowing any run of whitespace
    between words. None if absent."""
    toks = str(quote).split()
    if not toks:
        return None
    m = re.search(r"\s+".join(map(re.escape, toks)), text, flags=re.IGNORECASE)
    return (m.start(), m.end()) if m else None


def offsets_match(quote: str, text: str, start: int | None, end: int | None) -> bool:
    if start is None or end is None:
        return True
    return 0 <= start <= end <= len(text) and norm(text[start:end]) == norm(quote)


def check_evidence(ev: dict, text: str) -> bool:
    """True if the evidence quote is in the text and its offsets (if any) agree."""
    return quote_in_text(ev.get("quote"), text) and offsets_match(ev["quote"], text, ev.get("char_start"),
                                                                    ev.get("char_end"))


def make_evidence(evidence_id: str, requirement_ref: str, quote: str, text: str, **extra) -> dict:
    """Evidence item with offsets located in the text and `verified` set by the shared rule."""
    loc = locate(quote, text)
    ev = {"evidence_id": evidence_id, "requirement_id": requirement_ref, "quote": quote,
          "char_start": loc[0] if loc else None, "char_end": loc[1] if loc else None, **extra}
    ev["verified"] = check_evidence(ev, text)
    return ev
