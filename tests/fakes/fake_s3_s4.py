"""FAKE M3 / M4 components, for testing the shared plumbing (links, change handler, orchestrator)
before the real adapters exist. Hand-written for the R1 password-reset example of guide E.5; NOT a model and NOT
anyone's component output. Students may read it as an example of the expected shapes.
"""
from __future__ import annotations

import hashlib
import py_compile
from pathlib import Path

from shared.links import downstream


class FakeS4:
    """Artifacts for any active requirement that mentions a password (R1); other requirements get none."""

    @staticmethod
    def generate_artifacts(requirements, classifications, *, out_dir, issuer):
        out_dir = Path(out_dir); (out_dir / "code").mkdir(parents=True, exist_ok=True)
        ucs, classes, code = [], [], []
        for r in requirements:
            if "password" not in r["text"].lower():
                continue
            uc = {"use_case_id": issuer.next("UC"), "name": "Reset Password", "actors": ["User"],
                  "preconditions": [], "main_flow": ["User requests a reset", "System verifies identity",
                                                     "User sets a new password"],
                  "includes": [], "extends": [], "derived_from": [r["ref"]], "diagram_ref": None}
            ucs.append(uc)
            src = [uc["use_case_id"], r["ref"]]
            classes += [
                {"class_id": "CLS-User", "name": "User", "attributes": [{"name": "email", "type": "str"}],
                 "methods": [], "derived_from": src},
                {"class_id": "CLS-AuthenticationService", "name": "AuthenticationService", "attributes": [],
                 "methods": [{"name": "verify_identity", "params": ["user: User", "token: str"], "returns": "bool"}],
                 "derived_from": src},
                {"class_id": "CLS-PasswordResetService", "name": "PasswordResetService", "attributes": [],
                 "methods": [{"name": "reset_password", "params": ["token: str", "new_password: str"],
                              "returns": "bool"}], "derived_from": src}]
            for c in classes[-2:]:
                fname = "".join("_" + ch.lower() if ch.isupper() else ch for ch in c["name"]).lstrip("_") + ".py"
                p = out_dir / "code" / fname
                body = "\n".join(f"    def {m['name']}(self, {', '.join(m['params'])}) -> {m['returns']}: ..."
                                 for m in c["methods"])
                p.write_text(f"# trace: {', '.join([r['ref'], uc['use_case_id'], c['class_id']])}\n"
                             f"class User: ...\n\nclass {c['name']}:\n{body}\n")
                try:
                    py_compile.compile(str(p), doraise=True); ok = True
                except py_compile.PyCompileError:
                    ok = False
                code.append({"code_id": f"CODE-src/{fname}", "language": "python", "path": str(p.relative_to(out_dir.parent)),
                             "implements": [c["class_id"]], "derived_from": [c["class_id"], *src],
                             "checksum": "sha256:" + hashlib.sha256(p.read_bytes()).hexdigest(), "compiles": ok})
        cd = {"classes": classes, "relations": [{"from": "CLS-PasswordResetService", "to": "CLS-AuthenticationService",
                                                 "type": "dependency"}] if classes else [], "diagram_ref": None}
        return {"use_cases": ucs, "class_diagram": [cd], "code_skeletons": code, "artifact_evaluation": [],
                "diagnostics": []}


class FakeS3:
    """Graph rules of guide E.3 over the explicit links; no embedding model, so no inferred links."""

    @staticmethod
    def build_trace_links(requirements, artifacts, links, *, issuer):
        return []

    @staticmethod
    def coverage(requirements, artifacts, links):
        valid = [l for l in links if l["status"] == "valid"]
        active = {r["ref"] for r in requirements}
        into = lambda t, types: [l for l in valid if l["target_id"] == t and l["link_type"] in types]
        sup_uc = {u["use_case_id"] for u in artifacts["use_cases"]
                  if any(l["source_id"] in active for l in into(u["use_case_id"], ("realized_by", "traces_to")))}
        sup_cls = {c["class_id"] for c in artifacts["classes"]
                   if any(l["source_id"] in sup_uc for l in into(c["class_id"], ("designed_by",)))
                   or any(l["source_id"] in active for l in into(c["class_id"], ("traces_to",)))}
        sup_code = {c["code_id"] for c in artifacts["code"]
                    if any(l["source_id"] in sup_cls for l in into(c["code_id"], ("implemented_by",)))}
        all_art = ([u["use_case_id"] for u in artifacts["use_cases"]] + [c["class_id"] for c in artifacts["classes"]]
                   + [c["code_id"] for c in artifacts["code"]])
        unsupported = [a for a in all_art if a not in sup_uc | sup_cls | sup_code]
        covered = [r for r in sorted(active) if any(l["source_id"] == r and l["link_type"] in ("realized_by", "traces_to")
                                                    for l in valid)]
        frac = lambda a, b: round(a / b, 3) if b else None
        return {"requirements_total": len(active), "requirements_covered": len(covered),
                "uncovered_requirements": sorted(active - set(covered)), "artifacts_total": len(all_art),
                "unsupported_artifacts": [{"artifact_id": a, "reason": "no link to any active requirement"}
                                          for a in unsupported],
                "coverage": {"req_to_use_case": frac(len(covered), len(active))}, "consistency_checks": [],
                "extensions": {"note": "FAKE S3 (tests only)"}}

    @staticmethod
    def change_impact(change, links, artifacts, requirements):
        types = {u["use_case_id"]: "use_case" for u in artifacts["use_cases"]}
        types.update({c["class_id"]: "class" for c in artifacts["classes"]})
        types.update({c["code_id"]: "code" for c in artifacts["code"]})
        seen, impacted = set(), []
        for l, path in downstream(links, change["from_version"], statuses=("suspect",)):
            t = l["target_id"]
            if t in types and t not in seen:
                seen.add(t)
                impacted.append({"artifact_id": t, "artifact_type": types[t], "path": path,
                                 "impact": "may_require_change", "reason": "downstream of the changed requirement",
                                 "score": None})
        return {"change_id": change["change_id"], "impacted": impacted, "reclassification": None, "new_issues": [],
                "links_marked_suspect": change["links_marked_suspect"]}
