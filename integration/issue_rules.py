"""General rule-based issue detectors for the issue types M1's tools do not cover.

 The project brief assigns issue detection to
M1; these rules fill the gap so the pipeline covers every issue type of the brief. Every issue they produce
has `method: "rule:<name> (integration)"` and `extensions.author: "integration"`, so the report can say exactly what
produced it. M1's RaAAR and missing-information code are not changed.

Rules (word lists and patterns only; no model, standard library only):
  vague_term        ambiguity     vague or subjective words ("fast", "easy to use", "user-friendly", ...)
  untestable        untestable    a quality word ("available", "reliable", "secure", ...) with no number in the sentence
  number_no_unit    missing_info  a number that ends the clause with no unit after it ("shall be 10.")
  sensitive_data    missing_info  storing/sending sensitive data with no protection stated
  tbd               missing_info  "TBD", "TBC", "to be determined"
  compound          compound      "<action verb> ... and/or <action verb> ..." in one shall-clause
  conflict          conflict      two requirements equal except for a number, or "shall" vs "shall not"
  overlap           overlap       two requirements with high content-word overlap (synonyms merged)
  mixed_terms       inconsistency one document using two names from a synonym group ("customer"/"client")

Pronoun ambiguity is left to M1's RaAAR: a simple "2+ earlier noun phrases" rule was tried on 5 Dec and
dropped because it disagreed with every DAMIR gold label it touched (12 pronouns: 0 correct flags, 4 false, 4 missed).

Known weak spots are listed in PROJECT_INTEGRATION_GUIDE.md (H.4). All findings are proposals for human review.

Do not tune these rules to data/s1_testset/: that set was written by the same person, so its score shows the rules
run, not how accurate they are. See tests/unit/test_issue_rules.py for cases outside the test set.
"""
from __future__ import annotations

import re
from itertools import combinations

AUTHOR = "integration"
NUMBER_WORDS = re.compile(r"\b(?:two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fifteen|twenty|thirty|"
                          r"fifty|hundred|thousand|once|twice|half|percent)\b", re.I)

# ---------------- word lists ----------------
VAGUE = [
    "user-friendly", "user friendly", "easy to use", "easy to learn", "easy to understand", "easy", "simple",
    "intuitive", "fast", "quick", "quickly", "rapid", "rapidly", "efficient", "efficiently", "responsive",
    "appropriate", "appropriately", "adequate", "adequately", "sufficient", "reasonable", "flexible", "convenient",
    "as needed", "as appropriate", "as soon as possible", "if possible", "where possible", "normally", "usually",
    "approximately", "several", "many", "few", "minimal", "optimal", "seamless", "seamlessly", "state-of-the-art",
    "modern", "attractive", "high quality", "etc",
]
QUALITY = ["available", "reliable", "secure", "scalable", "robust", "maintainable", "portable", "stable",
           "fault-tolerant", "fault tolerant", "performant", "accurate", "extensible", "usable", "efficient"]
INTENSIFIER = r"(?:(?:highly|very|fully|extremely|sufficiently|adequately|always)\s+)?"
UNITS = {
    "ms", "millisecond", "milliseconds", "s", "sec", "secs", "second", "seconds", "min", "mins", "minute", "minutes",
    "hour", "hours", "hr", "hrs", "day", "days", "week", "weeks", "month", "months", "year", "years", "%", "percent",
    "b", "kb", "mb", "gb", "tb", "byte", "bytes", "kilobytes", "megabytes", "gigabytes", "pixel", "pixels", "px",
    "dpi", "users", "user", "characters", "character", "chars", "digits", "attempts", "times", "items", "records",
    "transactions", "requests", "pages", "rows", "lines", "words", "people", "clicks", "steps", "decimal", "places",
    "km", "m", "cm", "mm", "kg", "g", "hz", "mhz", "ghz", "kbps", "mbps", "gbps", "fps", "am", "pm", "x", "levels",
    "concurrent", "simultaneous", "languages", "colors", "colours", "options", "fields", "entries", "files",
}
ACTION_VERBS = {
    "access", "add", "allow", "approve", "archive", "assign", "book", "calculate", "cancel", "change", "check",
    "close", "configure", "create", "delete", "deny", "disable", "display", "download", "edit", "enable", "enter",
    "export", "filter", "generate", "import", "list", "lock", "log", "manage", "modify", "notify", "open", "order",
    "pay", "print", "process", "provide", "purchase", "receive", "record", "register", "reject", "remove", "rename",
    "reset", "restore", "retrieve", "save", "schedule", "search", "select", "send", "show", "sort", "store",
    "submit", "track", "transmit", "unlock", "update", "upload", "validate", "verify", "view", "maintain",
    "publish", "share", "sign", "submit", "upgrade", "backup", "copy", "move", "merge", "clear", "reserve", "rate",
}
SYNONYMS = [  # role and object names that are usually the same thing
    ["customer", "client", "buyer", "purchaser", "shopper"],
    ["administrator", "admin", "sysadmin", "system administrator"],
    ["employee", "staff member", "worker"],
    ["supplier", "vendor"],
    ["e-mail", "email"],
    ["login", "log-in", "logon", "sign-in", "signin"],
    ["username", "user name", "user id", "login name"],
]
VERB_SYNONYMS = {"change": "update", "modify": "update", "edit": "update", "amend": "update", "alter": "update",
                 "remove": "delete", "erase": "delete", "show": "display", "present": "display", "view": "display",
                 "see": "display", "save": "store", "keep": "store", "retain": "store", "client": "customer",
                 "buyer": "customer", "purchaser": "customer", "admin": "administrator"}
SENSITIVE = (r"(?:credit[- ]card(?: numbers?| details| data)?|card numbers?|payment (?:details|data|information)|"
             r"bank account(?: numbers?| details)?|passwords?|social security numbers?|ssns?|"
             r"personal (?:data|information|details)|medical records?|health (?:records?|data|information)|"
             r"date of birth|passport numbers?)")
STORE_VERBS = r"(?:store|stores|save|saves|keep|keeps|retain|retains|record|records|transmit|transmits|send|sends|log|logs)"
PROTECTION = re.compile(r"\b(?:encrypt\w*|hash\w*|mask\w*|protect\w*|secur\w*|tokeni[sz]\w*|pci|access control|"
                        r"authori[sz]\w*|restricted|salted|https|tls|ssl)\b", re.I)
STOP = {"the", "a", "an", "shall", "should", "must", "will", "be", "to", "of", "and", "or", "system", "able", "with",
        "in", "on", "for", "by", "their", "its", "its", "her", "is", "are", "this", "that", "all", "each", "every",
        "any", "only", "it", "they", "them", "from", "at", "as", "not", "can", "may", "within", "than"}


# ---------------- helpers ----------------
def _stem(w: str) -> str:
    w = w.lower()
    for suf in ("ies", "es", "s"):
        if len(w) > 4 and w.endswith(suf) and not w.endswith("ss"):
            return w[: -len(suf)] + ("y" if suf == "ies" else "")
    return w


def _norm_word(w: str) -> str:
    s = _stem(w)
    return VERB_SYNONYMS.get(s, s)


def _content(text: str) -> list[str]:
    return [_norm_word(w) for w in re.findall(r"[A-Za-z][A-Za-z'-]*", text) if w.lower() not in STOP]


def _issue(itype, refs_quotes, explanation, question, rule, **extra):
    refs = list(dict.fromkeys(r for r, _ in refs_quotes))
    ext = {"author": AUTHOR, "rule": rule, **extra.pop("extensions", {})}
    return {"issue_type": itype, "requirement_ids": refs,
            "quotes": [{"requirement_id": r, "quote": q} for r, q in refs_quotes], "explanation": explanation,
            "question": question, "method": f"rule:{rule} ({AUTHOR})", "confidence": None, "extensions": ext, **extra}


def _subject(text: str) -> str:
    m = re.match(r"\s*(.+?)\s+(?:shall|should|must|will)\b", text, re.I)
    return (m.group(1)[0].lower() + m.group(1)[1:]) if m else "this value"


def _clauses(text: str):
    """(start, clause) pieces split at ; and sentence ends, so rules stay inside one statement"""
    pos = 0
    for part in re.split(r"(?<=[.;!?])\s+", text):
        start = text.find(part, pos)
        yield start, part
        pos = start + len(part)


# ---------------- single-requirement rules ----------------
def vague_and_untestable(ref: str, text: str) -> list[dict]:
    out, taken = [], []
    if re.search(r"\d", text) or NUMBER_WORDS.search(text):  # a measurable target is given in the requirement
        return out
    for q in QUALITY:  # predicate use only: "shall be (highly) available", not "available parts"
        for m in re.finditer(rf"\b(?:shall|should|must|will)(?:\s+(?:always|also))?\s+(?:be|remain|stay)\s+({INTENSIFIER}{re.escape(q)})\b"
                             r"(?!\s+(?:for|to|in|on|as|from|via|at|by|when|if|after|before)\b)", text, re.I):
            taken.append((m.start(1), m.end(1)))
            word = m.group(1)
            out.append(_issue("untestable", [(ref, word)], f"'{word}' states a quality with no measurable target.",
                              f"What measurable target applies to '{word}' (for example a percentage, time or count)?",
                              "untestable", source_type="unmeasured_quality"))
    for v in sorted(VAGUE, key=len, reverse=True):  # longest phrase first: "easy to use" before "easy"
        for m in re.finditer(rf"(?<![\w-]){re.escape(v)}(?![\w-])", text, re.I):
            if any(a < m.end() and m.start() < b for a, b in taken):
                continue
            taken.append((m.start(), m.end()))
            word = m.group(0)
            out.append(_issue("ambiguity", [(ref, word)], f"'{word}' is vague: readers can interpret it differently "
                              "and it cannot be tested as written.", f"What measurable value or criterion is meant by "
                              f"'{word}'?", "vague_term", source_type="vague_term"))
    return out



def missing_information(ref: str, text: str) -> list[dict]:
    out = []
    for m in re.finditer(r"(?<![\d.])\d+(?:[.,]\d+)?(?![\d]|\.\d)", text):
        if re.search(r"(?:section|chapter|table|figure|fig\.|reference|ref\.|memorandum|document|doc\.|paragraph|"
                     r"appendix|annex|clause|standard|iso|ieee|no\.|number|version|issue|rev\.?|§|(?-i:[A-Z]{2,})-?)\s*$",
                     text[: m.start()], re.I) or re.search(r"\d\.$|\d\s*[xX×]$|\d \s*$", text[: m.start()]):
            continue  # references to sections, documents and standards are identifiers, not quantities
        after = text[m.end():]
        nxt = re.match(r"\s*([A-Za-z%]+)", after)
        ends_clause = re.match(r"\s*(?:[.;,)]|$|\band\b|\bor\b)", after)
        if re.search(r"\b[A-Z][A-Za-z]*\s*$", text[: m.start()]) or re.match(r"\s*(?:and|or|to|-)\s*\d", after) \
                or re.match(r"[.,]?\d*\s*[xX]\b", after):
            continue  # "Firefox 1.0", "Windows 2000" (product or version), "between 1 and 30 miles" (range start)
        if re.search(r"(?:^|[(\u2022*-])\s*$", text[: m.start()]) or re.match(r"\)", after):
            continue  # list markers: "(1)", "1)", "• 7", a number at the start of the text
        before = text[max(0, m.start() - 12): m.start()].lower()
        if ends_clause and not (nxt and nxt.group(1).lower() in UNITS) and not re.search(r"(?:\$|€|£|version |release |section |\bv)$", before):
            subj = _subject(text)
            out.append(_issue("missing_information", [(ref, m.group(0))], f"The number {m.group(0)} has no unit.",
                              f"What is the unit of {m.group(0)} ({subj})?", "number_no_unit",
                              source_type="missing_unit", missing_item=f"the unit of {subj}"))
    m = re.search(rf"\b{STORE_VERBS}\b(?:\s+[\w'’-]+){{0,4}}?\s+{SENSITIVE}\b", text, re.I)
    if m and not PROTECTION.search(text):
        data = re.search(SENSITIVE, m.group(0), re.I).group(0)
        out.append(_issue("missing_information", [(ref, m.group(0))], f"Sensitive data ({data}) is stored or sent, "
                          "but no protection (encryption, masking, access control) is stated.",
                          f"How must the {data} be protected when stored or sent?", "sensitive_data",
                          source_type="unprotected_sensitive_data",
                          missing_item=f"how the {data} are protected"))
    for m in re.finditer(r"\b(?:TBD|TBC|TBA|to be (?:determined|defined|decided|confirmed))\b", text, re.I):
        out.append(_issue("missing_information", [(ref, m.group(0))], "The requirement leaves a detail open "
                          f"('{m.group(0)}').", "What is the value or decision marked as open?", "tbd",
                          source_type="tbd", missing_item="the open detail"))
    return out


def compound(ref: str, text: str) -> list[dict]:
    out = []
    for start, clause in _clauses(text):
        head = re.search(r"\b(?:shall|should|must|will)(?:\s+not)?(?:\s+be\s+able\s+to|\s+allow\s+\w+\s+to)?\s+"
                         r"(?:also\s+)?([a-z]+)\b", clause, re.I)
        if not head or _stem(head.group(1)) not in ACTION_VERBS and head.group(1).lower() not in ACTION_VERBS:
            continue
        rest = clause[head.end():]
        m = re.search(r"\s(and|or|and/or|as well as)\s+(?:then\s+|also\s+)?([a-z]+)\b", rest, re.I)
        if not m or m.group(2).lower() not in ACTION_VERBS:
            continue
        # the verb after "and" must start an action: next word is not a noun-list continuation like "and print outs"
        tail = re.match(r"[^,.;]*", rest[m.end():]).group(0)
        quote = (clause[head.start(1): head.end() + m.end()] + tail).strip()
        out.append(_issue("compound", [(ref, quote)], f"Two actions ('{head.group(1)}' and '{m.group(2)}') are "
                          "combined in one requirement, so each cannot be traced or tested on its own.",
                          f"Should '{head.group(1)}' and '{m.group(2)}' be split into separate requirements?",
                          "compound", source_type="multiple_actions"))
    return out


# ---------------- pairwise rules ----------------
NUM = re.compile(r"\b\d+(?:[.,]\d+)?\s*(?:%|[A-Za-z]+)?")


def _jaccard(a: set, b: set) -> float:
    return len(a & b) / len(a | b) if a | b else 0.0




def _contained(a: set, b: set) -> bool:
    """overlap: every content word of the shorter requirement (synonyms merged) appears in the other one"""
    small, big = (a, b) if len(a) <= len(b) else (b, a)
    return len(small) >= 3 and small <= big


def pairwise(reqs: list[dict], overlap_threshold: float = 0.6) -> list[dict]:
    out = []
    feats = {}
    for r in reqs:
        t = r["text"]
        feats[r["ref"]] = {"words": set(_content(re.sub(r"\d+(?:[.,]\d+)?", " ", t))),
                           "nums": [m.group(0).strip() for m in NUM.finditer(t) if re.match(r"\d", m.group(0))],
                           "neg": bool(re.search(r"\b(?:shall|must|should|will)\s+not\b|\bnever\b", t, re.I))}
    for a, b in combinations(reqs, 2):
        fa, fb = feats[a["ref"]], feats[b["ref"]]
        sim = _jaccard(fa["words"] - {"not", "never"}, fb["words"] - {"not", "never"})
        if sim < overlap_threshold:
            continue
        ta, tb = a["text"], b["text"]
        if fa["words"] == fb["words"] and fa["nums"] and fb["nums"] and fa["nums"] != fb["nums"]:
            qa, qb = _diff_phrase(ta, fa["nums"], fb["nums"]), _diff_phrase(tb, fb["nums"], fa["nums"])
            out.append(_issue("conflict", [(a["ref"], qa), (b["ref"], qb)],
                              f"The two requirements are the same except for the value: '{qa}' vs '{qb}'.",
                              f"Which value applies: '{qa}' or '{qb}'?", "conflict",
                              source_type="conflicting_values", extensions={"similarity": round(sim, 2)}))
        elif fa["neg"] != fb["neg"] and sim >= 0.8:
            out.append(_issue("conflict", [(a["ref"], _modal(ta)), (b["ref"], _modal(tb))],
                              "One requirement demands what the other forbids.", "Which of the two statements holds?",
                              "conflict", source_type="shall_vs_shall_not", extensions={"similarity": round(sim, 2)}))
        elif _contained(fa["words"], fb["words"]):
            qa, qb = _shared_phrase(ta, fa["words"] & fb["words"]), _shared_phrase(tb, fa["words"] & fb["words"])
            out.append(_issue("overlap", [(a["ref"], qa), (b["ref"], qb)],
                              f"The two requirements describe largely the same thing (word overlap {sim:.2f}).",
                              "Are these the same requirement? If so, which wording should be kept?", "overlap",
                              source_type="near_duplicate", extensions={"similarity": round(sim, 2)}))
    return out


def _diff_phrase(text, mine, other):
    for n in mine:
        if n not in other:
            m = re.search(rf"(?:\b\w+\s+)?{re.escape(n)}", text)
            return m.group(0) if m else n
    return mine[0]


def _modal(text):
    m = re.search(r"\b(?:shall|must|should|will)(?:\s+not)?\s+\w+", text, re.I)
    return m.group(0) if m else text.split()[0]


def _shared_phrase(text, shared):
    """shortest span from the main verb (or first shared word) to the last shared content word"""
    words = list(re.finditer(r"[A-Za-z][A-Za-z'-]*", text))
    hits = [w for w in words if w.group(0).lower() not in STOP and _norm_word(w.group(0)) in shared]
    if not hits:
        return text.split()[0]
    verb = re.search(r"\b(?:shall|should|must|will)(?:\s+be\s+able\s+to)?\s+([A-Za-z]+)", text, re.I)
    start = verb.start(1) if verb and _norm_word(verb.group(1)) in shared else hits[0].start()
    return text[start: hits[-1].end()]


def mixed_terms(reqs: list[dict]) -> list[dict]:
    out = []
    for group in SYNONYMS:
        first = {}
        for r in reqs:
            for term in group:
                m = re.search(rf"\b{re.escape(term)}s?\b", r["text"], re.I)
                if m and term not in first:
                    first[term] = (r["ref"], m.group(0))
        if len(first) >= 2:
            (t1, (r1, q1)), (t2, (r2, q2)) = list(first.items())[:2]
            if r1 == r2:
                continue
            out.append(_issue("inconsistency", [(r1, q1), (r2, q2)], f"The document uses both '{q1}' and '{q2}', "
                              "which usually name the same thing.", f"Are '{q1}' and '{q2}' the same? If so, which "
                              "term should be used everywhere?", "mixed_terms", source_type="inconsistent_terminology",
                              extensions={"terms_found": sorted(first)}))
    return out


# ---------------- entry point ----------------
def detect(requirements: list[dict], *, skip: set[tuple[str, str]] = frozenset()) -> list[dict]:
    """requirements: dicts with `ref` and `text`. skip: (ref, rule) pairs already covered by another detector."""
    out = []
    for r in requirements:
        for fn in (vague_and_untestable, missing_information, compound):
            out += [i for i in fn(r["ref"], r["text"]) if (r["ref"], i["extensions"]["rule"]) not in skip]
    out += pairwise(requirements)
    out += mixed_terms(requirements)
    return out
