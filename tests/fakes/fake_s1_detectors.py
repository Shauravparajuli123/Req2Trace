"""FAKE M1 detectors for testing the integration plumbing (converter, scoring, pipeline hook).

It does not detect anything: it looks up hard-coded answers for the test set by requirement text. It must never be
used as, or reported as, M1's result. It also shows the exact output format `detect` must return.
"""
from __future__ import annotations

# requirement text (start) -> list of (issue_type, [(other requirement text start or None, quote)], explanation,
# question, extra fields)
ANSWERS = {
    "The system shall allow users to reset their password.": [
        ("missing_information", [("reset their password",)], "The requirement allows a password reset but does not "
         "say how the user's identity is verified first.", "How should the user's identity be verified before a "
         "password reset?", {"missing_item": "how the user's identity is verified before the reset",
                             "severity": "high"})],
    "The system shall send the monthly report to the manager after it is approved.": [
        ("ambiguity", [("it",)], "'it' could refer to the monthly report or the manager.",
         "What does 'it' refer to: the monthly report or the manager?",
         {"source_type": "anaphoric_ambiguity",
          "extensions": {"candidates": [{"text": "the monthly report"}, {"text": "the manager"}]}})],
    "The search page shall load fast.": [
        ("ambiguity", [("load fast",)], "'fast' has no measurable value.", "How fast must the search page load?",
         {"source_type": "vague_term"})],
    "The system shall be highly available.": [
        ("untestable", [("highly available",)], "No availability target is given.",
         "What availability is required (for example 99.9%)?", {})],
    "The user interface shall be easy to use.": [
        ("ambiguity", [("easy to use",)], "'easy to use' has no measurable criterion.",
         "How will ease of use be measured?", {"source_type": "vague_term"})],
    "The administrator shall create user accounts and delete inactive accounts.": [
        ("compound", [("create user accounts and delete inactive accounts",)], "Two actions in one requirement.",
         None, {})],
}
PAIRS = [  # (issue_type, text A, quote A, text B, quote B, explanation, question)
    ("conflict", "The system shall display search results within 2 seconds.", "within 2 seconds",
     "The system shall display search results within 5 seconds.", "within 5 seconds",
     "Two different time limits for displaying search results.", "Which limit applies: 2 or 5 seconds?"),
    ("inconsistency", "Customers shall be able to view the status of their orders.", "Customers",
     "Clients shall be able to cancel an order before shipping.", "Clients",
     "'Customers' and 'Clients' seem to name the same role.", "Are customers and clients the same role?"),
    ("overlap", "Registered users shall be able to update their delivery address.", "update their delivery address",
     "A registered user shall be able to change the delivery address stored in their profile.",
     "change the delivery address", "Both requirements describe changing the delivery address.", None),
]
SINGLE_EXTRA = {
    "The system shall store customer credit card numbers.": ("missing_information", "store customer credit card "
        "numbers", "Sensitive data is stored but its protection is not stated.", "How must stored card numbers be "
        "protected?", {"missing_item": "how the stored card numbers are protected"}),
    "The maximum upload size shall be 10.": ("missing_information", "10", "The number has no unit.",
        "What is the unit of the maximum upload size?", {"missing_item": "the unit of the maximum upload size"}),
}


def detect(requirements: list[dict]) -> list[dict]:
    by_text = {r["text"]: r["ref"] for r in requirements}
    out = []
    for r in requirements:
        for itype, quotes, expl, q, extra in ANSWERS.get(r["text"], []):
            out.append({"issue_type": itype, "requirement_ids": [r["ref"]],
                        "quotes": [{"requirement_id": r["ref"], "quote": quotes[0][0]}], "explanation": expl,
                        "question": q, "method": "fake (tests only)", **extra})
        if r["text"] in SINGLE_EXTRA:
            itype, quote, expl, q, extra = SINGLE_EXTRA[r["text"]]
            out.append({"issue_type": itype, "requirement_ids": [r["ref"]],
                        "quotes": [{"requirement_id": r["ref"], "quote": quote}], "explanation": expl,
                        "question": q, "method": "fake (tests only)", **extra})
    for itype, ta, qa, tb, qb, expl, q in PAIRS:
        if ta in by_text and tb in by_text:
            a, b = by_text[ta], by_text[tb]
            out.append({"issue_type": itype, "requirement_ids": [a, b],
                        "quotes": [{"requirement_id": a, "quote": qa}, {"requirement_id": b, "quote": qb}],
                        "explanation": expl, "question": q, "method": "fake (tests only)"})
    return out
