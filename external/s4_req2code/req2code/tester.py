"""Tester agent: requirement-based acceptance tests for the generated code skeletons.

1. generate_tests  - the Tester agent (LLM) reads ONLY the requirements of a case and writes structural
                     acceptance tests (JSON). It never sees the shared model, the generated code or the gold model.
2. code_structure  - reads a generated model.py with Python's ast (the code is never executed)
3. run_tests       - checks every test against that structure -> pass / fail per test
4. gold_structure  - builds the same structure from the gold model (PlantUML for D2/D4, name lists for D1/D3),
                     so the tests themselves can be validated (a test that fails on the gold model is a bad test)

Check types (all names are matched after lower-casing, CamelCase splitting and lemmatisation):
  class_exists    {"class"}                      a class with that name exists
  has_attribute   {"class","attribute"}          the class (or a superclass) has that field
  association     {"a","b"}                      a field of a is typed with b, or a field of b with a
  to_many         {"a","b"}                      a holds a collection (List/Set/...) of b
  generalization  {"child","parent"}             class child(parent)  (also indirect)
  enum_values     {"class","values"}             an Enum with these values, or subclasses with these names
  use_case        {"use_case","actor"?}          a method realises the use case (docstring or method name)
"""
from __future__ import annotations

import ast
import difflib
import json
import re
from pathlib import Path

from .evaluate import toks
from .hints import chunks

CHECKS = {
    "class_exists": ("class",),
    "has_attribute": ("class", "attribute"),
    "association": ("a", "b"),
    "to_many": ("a", "b"),
    "generalization": ("child", "parent"),
    "enum_values": ("class", "values"),
    "use_case": ("use_case",),
}

SYSTEM = """You are a software test engineer. You write structural acceptance tests for an object-oriented
code skeleton that a team will build from the requirements below. You do NOT see the code.

Write tests ONLY for what a requirement states explicitly. Do not invent classes, attributes or
relations that the text does not mention. Use singular CamelCase class names (Robot, TaskExecution)
and camelCase attribute names (startTime).

Allowed checks (exact JSON keys):
  {"check":"class_exists","class":"C"}                      a concept the system must represent as a class
  {"check":"has_attribute","class":"C","attribute":"a"}     a property of C (a simple value: id, name, date, price ...)
  {"check":"association","a":"A","b":"B"}                   A and B are related (has, owns, belongs to, performs ...)
  {"check":"to_many","a":"A","b":"B"}                       one A has MANY B (plural, "several", "one or more", "list of")
  {"check":"generalization","child":"C","parent":"P"}       C is a kind / type of P
  {"check":"enum_values","class":"E","values":["V1","V2"]}  E can only be one of a fixed set of values
  {"check":"use_case","actor":"Role","use_case":"Verb Object"}   user stories / use cases: what a user can do

Rules:
- Every test carries "req" = the requirement id it comes from (e.g. "R4").
- At most 4 tests per requirement; prefer the most important facts.
- For a user story "As a <role>, I want to <goal>", write one use_case test (short verb-object name,
  e.g. "Create Game") and, if the goal names a domain concept, one class_exists test.
- Answer with JSON only: {"tests": [ {...}, ... ]}"""

EXAMPLE_REQ = """R2: There are robots that have an id.
R3: Robots can be of type cleaning robot and transport robot.
R4: Robots can perform tasks, which have an id.
R7: The location can be either corridors or rooms."""

EXAMPLE_OUT = json.dumps({"tests": [
    {"req": "R2", "check": "class_exists", "class": "Robot"},
    {"req": "R2", "check": "has_attribute", "class": "Robot", "attribute": "id"},
    {"req": "R3", "check": "generalization", "child": "CleaningRobot", "parent": "Robot"},
    {"req": "R3", "check": "generalization", "child": "TransportRobot", "parent": "Robot"},
    {"req": "R4", "check": "has_attribute", "class": "Task", "attribute": "id"},
    {"req": "R4", "check": "association", "a": "Robot", "b": "Task"},
    {"req": "R7", "check": "enum_values", "class": "Location", "values": ["Corridor", "Room"]}]})

EXAMPLE_US = """R1: As a moderator, I want to create a new game by entering a name and an optional description.
R2: As a moderator, I want to invite estimators by giving them a link."""

EXAMPLE_US_OUT = json.dumps({"tests": [
    {"req": "R1", "check": "use_case", "actor": "Moderator", "use_case": "Create Game"},
    {"req": "R1", "check": "class_exists", "class": "Game"},
    {"req": "R1", "check": "has_attribute", "class": "Game", "attribute": "name"},
    {"req": "R2", "check": "use_case", "actor": "Moderator", "use_case": "Invite Estimator"},
    {"req": "R2", "check": "class_exists", "class": "Estimator"}]})


# ------------------------------------------------------------------------------------------ 1. the agent
def _valid(t: dict, req_ids: set) -> bool:
    need = CHECKS.get(t.get("check"))
    if not need or not all(isinstance(t.get(k), (str, list)) and t.get(k) for k in need):
        return False
    if t["check"] == "enum_values" and not isinstance(t["values"], list):
        return False
    return str(t.get("req", "")) in req_ids


def generate_tests(llm, reqs: list[dict], seed: int = 4242, budget: int = 3000, log: list | None = None) -> list[dict]:
    """One LLM call per chunk of requirements; returns the validated, de-duplicated tests."""
    req_ids = {r["id"] for r in reqs}
    tests, seen = [], set()
    for k, part in enumerate(chunks(reqs, budget)):
        user = (f"Example (domain description)\nRequirements:\n{EXAMPLE_REQ}\nTests:\n{EXAMPLE_OUT}\n\n"
                f"Example (user stories)\nRequirements:\n{EXAMPLE_US}\nTests:\n{EXAMPLE_US_OUT}\n\n"
                "Now write the tests for these requirements.\nRequirements:\n"
                + "\n".join(f"{r['id']}: {r['text']}" for r in part) + "\nTests:")
        js, rec = llm.ask_json(SYSTEM, user, seed=seed + k, tag="tester")
        if log is not None:
            log.append({"step": "tester", "chunk": k, "seconds": rec.get("seconds", 0), "cached": rec.get("cached"),
                        "ok": js is not None})
        for t in (js or {}).get("tests", []) if isinstance(js, dict) else []:
            if not isinstance(t, dict) or not _valid(t, req_ids):
                continue
            key = json.dumps({k2: t[k2] for k2 in sorted(t) if k2 != "id"}, sort_keys=True).lower()
            if key not in seen:
                seen.add(key)
                tests.append(t)
    for i, t in enumerate(tests, 1):
        t["id"] = f"T{i}"
    return tests


# ------------------------------------------------------------------------------------------ name matching
def norm(name: str) -> str:
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", str(name))
    return " ".join(toks(s))


def same(a: str, b: str) -> bool:
    x, y = norm(a), norm(b)
    if not x or not y:
        return False
    cx, cy = x.replace(" ", ""), y.replace(" ", "")
    if x == y or cx == cy:
        return True
    short, long_ = sorted((cx, cy), key=len)                 # head noun: 'JavaField' ~ 'Field', 'EclipsePlugin' ~ 'PlugIn'
    if len(short) >= 5 and long_.endswith(short) and (" " in x or " " in y):
        return True
    return difflib.SequenceMatcher(None, x, y).ratio() >= 0.88


def find(names, name):
    names = list(names)
    exact = [n for n in names if norm(n).replace(" ", "") == norm(name).replace(" ", "")]
    return exact[0] if exact else next((n for n in names if same(n, name)), None)


# ------------------------------------------------------------------------------------------ 2. structure of the code
def _ann(node) -> str:
    try:
        return ast.unparse(node) if node is not None else ""
    except Exception:
        return ""


def code_structure(path: Path) -> dict:
    """{'classes': {name: {'bases', 'fields': {field: type}, 'methods': {name: docstring}, 'enum': [values]}}}"""
    tree = ast.parse(Path(path).read_text(encoding="utf-8"))
    classes = {}
    for node in [n for n in ast.walk(tree) if isinstance(n, ast.ClassDef)]:
        bases = [_ann(b).split(".")[-1] for b in node.bases]
        fields, methods, enum = {}, {}, []
        is_enum = any(b in ("Enum", "IntEnum", "StrEnum") for b in bases)
        for st in node.body:
            if isinstance(st, ast.AnnAssign) and isinstance(st.target, ast.Name):
                fields[st.target.id] = _ann(st.annotation)
            elif isinstance(st, ast.Assign):
                for t in st.targets:
                    if isinstance(t, ast.Name):
                        (enum.append(t.id) if is_enum else fields.setdefault(t.id, ""))
            elif isinstance(st, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if st.name == "__init__":
                    params = {a.arg: _ann(a.annotation) for a in st.args.args[1:]}
                    for sub in ast.walk(st):                 # self.x = ... / self.x: T = ...
                        tgt = sub.target if isinstance(sub, ast.AnnAssign) else None
                        tg = [tgt] if tgt is not None else (sub.targets if isinstance(sub, ast.Assign) else [])
                        for t in tg:
                            if isinstance(t, ast.Attribute) and isinstance(t.value, ast.Name) and t.value.id == "self":
                                typ = _ann(sub.annotation) if isinstance(sub, ast.AnnAssign) else ""
                                if not typ and isinstance(sub.value, ast.Name):
                                    typ = params.get(sub.value.id, "")
                                if not typ and isinstance(sub.value, (ast.List, ast.ListComp)):
                                    typ = "List"
                                fields[t.attr] = typ or fields.get(t.attr, "")
                    for a, typ in params.items():
                        fields.setdefault(a, typ)
                elif not st.name.startswith("_"):
                    methods[st.name] = ast.get_docstring(st) or ""
        classes[node.name] = {"bases": bases, "fields": fields, "methods": methods, "enum": enum}
    return {"classes": classes}


# ------------------------------------------------------------------------------------------ 4. structure of the gold model
_MANY = re.compile(r"\*|\b([2-9]|\d{2,})\b")
_REL = re.compile(r'^\s*(\w+)\s*(?:"([^"]*)")?\s*([<|*o.\-]*-[-.]*[>|*o]*|[<|*o.\-]*\.\.[.\-]*[>|*o]*)\s*(?:"([^"]*)")?\s*(\w+)')


def gold_structure(gold: dict, case: str) -> dict:
    """Same shape as code_structure plus 'assoc' {(a,b): many_b} and 'use_cases'. Returns what can be checked."""
    S = {"classes": {}, "assoc": {}, "use_cases": [], "checkable": set()}

    def cls(n):
        return S["classes"].setdefault(n, {"bases": [], "fields": {}, "methods": {}, "enum": []})

    uml = gold.get("plantuml")
    if uml:
        S["checkable"] |= {"class_exists", "has_attribute", "association", "to_many", "generalization", "enum_values"}
        cur = None
        for line in uml.splitlines():
            s = line.strip()
            m = re.match(r"^(abstract\s+class|class|enum|interface)\s+\"?(\w+)\"?.*?(\{)?\s*(\})?$", s)
            if m:
                cur = cls(m.group(2))
                cur["kind"] = m.group(1)
                cur = cur if m.group(3) and not m.group(4) else None
                continue
            if cur is not None:
                if s.startswith("}"):
                    cur = None
                elif s and not s.startswith(("'", "--", "..")):
                    name = re.split(r"[:\s(]", s.lstrip("+-#~ "))[0]
                    if name:
                        (cur["enum"].append(name) if cur.get("kind") == "enum" else cur["fields"].setdefault(name, s))
                continue
            m = re.match(r"^\(\s*(\w+)\s*,\s*(\w+)\s*\)\s*\.\.\s*(\w+)", s)        # association class (A, B) .. C
            if m:
                a, b, c = m.groups()
                for x, y in ((a, b), (c, a), (c, b)):
                    S["assoc"][(x, y)] = S["assoc"].get((x, y), False)
                continue
            m = _REL.match(s)
            if m and m.group(1) not in ("class", "enum", "package"):
                a, la, arrow, lb, b = m.groups()
                if "|>" in arrow:
                    cls(a)["bases"].append(b)
                elif "<|" in arrow:
                    cls(b)["bases"].append(a)
                else:                                       # datasets put multiplicities on either end:
                    many = bool(_MANY.search(f"{la or ''} {lb or ''}"))   # any '*' or a number >= 2 = to-many
                    S["assoc"][(a, b)] = S["assoc"].get((a, b), False) or many
                    S["assoc"][(b, a)] = S["assoc"].get((b, a), False) or many
    if case.startswith("D1/"):
        S["checkable"] |= {"class_exists", "use_case"}
        for c in (gold.get("classes") or []):
            cls(c["name"])
        for p in (gold.get("associations") or []):
            S["assoc_stems"] = S.get("assoc_stems", []) + [tuple(p["pair"])]
        S["checkable"].add("association")
        S["use_cases"] = [u.get("goal", "") for u in ((gold.get("use_case_draft") or {}).get("use_cases") or [])]
    if case.startswith("D3/"):
        S["use_cases"] = [u.get("name", "") for u in (gold.get("use_cases") or [])]
        if S["use_cases"]:                       # some D3 gold files (e.g. itrust) have no use-case list
            S["checkable"] |= {"use_case"}
    return S


# ------------------------------------------------------------------------------------------ 3. run the tests
def _mentions(typ: str, target: str) -> bool:
    return any(same(w, target) for w in re.findall(r"[A-Za-z_]\w*", typ or ""))


def _ancestors(classes: dict, name: str, depth: int = 0) -> list:
    c = classes.get(name)
    if not c or depth > 6:
        return []
    out = []
    for b in c["bases"]:
        k = find(classes, b) or b
        out += [k] + _ancestors(classes, k, depth + 1)
    return out


def check(t: dict, S: dict) -> bool:
    C = S["classes"]
    k = t["check"]
    if k == "class_exists":
        return find(C, t["class"]) is not None
    if k == "has_attribute":
        c = find(C, t["class"])
        if not c:
            return False
        for cc in [c] + _ancestors(C, c):
            if cc in C and find(C[cc]["fields"], t["attribute"]):
                return True
        return False
    if k in ("association", "to_many"):
        if "assoc" in S and S["assoc"]:
            up = lambda n: [n] + ([] if not find(C, n) else _ancestors(C, find(C, n)))   # inherited associations count
            A, B = up(t["a"]), up(t["b"])
            for (x, y), many in S["assoc"].items():
                if any(same(x, a) for a in A) and any(same(y, b) for b in B) and (k == "association" or many):
                    return True
                if k == "association" and any(same(x, b) for b in B) and any(same(y, a) for a in A):
                    return True
        for x, y in S.get("assoc_stems", []):                          # D1 gold: word stems
            na, nb = norm(t["a"]).replace(" ", ""), norm(t["b"]).replace(" ", "")
            if (na.startswith(x) and nb.startswith(y)) or (na.startswith(y) and nb.startswith(x)):
                return True
        a, b = find(C, t["a"]), find(C, t["b"])
        if not a:
            return False
        for typ in C[a]["fields"].values():
            if _mentions(typ, t["b"]) and (k == "association" or re.search(r"\b(List|list|Set|set|Sequence|Iterable|Collection|tuple|Tuple|dict|Dict)\b", typ)):
                return True
        if k == "association" and b:
            return any(_mentions(typ, t["a"]) for typ in C[b]["fields"].values())
        return False
    if k == "generalization":
        c, p = find(C, t["child"]), t["parent"]
        return bool(c) and any(same(x, p) for x in _ancestors(C, c) + C[c]["bases"])
    if k == "enum_values":
        vals = t["values"]
        e = find(C, t["class"])
        if e and C[e]["enum"] and all(find(C[e]["enum"], v) for v in vals):
            return True
        subs = [n for n in C if any(same(b, t["class"]) for b in C[n]["bases"])]
        return bool(subs) and all(find(subs, v) for v in vals)
    if k == "use_case":
        uc = t["use_case"]
        if S.get("use_cases"):
            return any(uc_match(uc, u) for u in S["use_cases"])
        for c in C.values():
            for m, doc in c["methods"].items():
                q = re.search(r'"([^"]+)"', doc or "")
                if (q and uc_match(uc, q.group(1))) or uc_match(uc, m):
                    return True
        return False
    return False


_STOP = {"a", "an", "the", "my", "new", "to", "of", "for", "and", "or", "all", "some", "their", "its", "her", "its", "i", "e"}


def _stem(w: str) -> str:
    return w[:5] if len(w) > 5 else w


def _words(s: str) -> list:
    s = re.sub(r"\(.*?\)", " ", s).replace("log in", "login").replace("Log In", "Login").replace("LogIn", "Login")
    return [_stem(w) for w in norm(s).split() if w not in _STOP and w not in {"be", "able", "have", "get", "use"}]


def uc_match(test_uc: str, cand: str) -> bool:
    """Test use case ~ candidate (gold goal or code use case): verb+object match, or at least 2/3 of the
    test's content words (5-letter stems) appear in the candidate and at least 2 do.
    'Start Countdown Timer' ~ 'be able start a two-minute countdown timer'."""
    if same(test_uc, cand) or _verb_obj(test_uc, cand):
        return True
    tw, cw = _words(test_uc), set(_words(cand))
    if not tw:
        return False
    hit = sum(w in cw for w in tw)
    cl = _words(cand)
    return (hit >= 2 and hit / len(tw) >= 2 / 3) or (len(tw) == 1 and bool(cl) and cl[0] == tw[0])


def _verb_obj(a: str, b: str) -> bool:
    """Use-case match: same verb, and every object word of the shorter name appears in the longer one.
    'Create Game' ~ 'createNewGame' ~ 'create a new game';  'Save Information' ~ 'save my personal information (...)'."""
    x = [w for w in norm(re.sub(r"\(.*?\)", " ", a)).split() if w not in _STOP]
    y = [w for w in norm(re.sub(r"\(.*?\)", " ", b)).split() if w not in _STOP]
    if len(x) < 2 or len(y) < 2 or x[0] != y[0]:
        return False
    short, long_ = (x, y) if len(x) <= len(y) else (y, x)
    return all(w in long_[1:] for w in short[1:])


def run_tests(tests: list[dict], S: dict, only_checkable: bool = False) -> list[dict]:
    out = []
    for t in tests:
        if only_checkable and t["check"] not in S.get("checkable", set()):
            continue
        try:
            ok = check(t, S)
        except Exception:
            ok = False
        out.append({**t, "passed": bool(ok)})
    return out
