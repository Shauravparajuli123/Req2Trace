"""End-of-pipeline report for one run folder: REPORT.md + report.html (requirement -> issue -> evidence -> resolution
-> refined version -> use case -> classes -> code, coverage, change impact, diagnostics). Reads only the shared JSON
files of the run; changes nothing.

usage: .venv/bin/python -m integration.report runs/<run_id>
"""
from __future__ import annotations

import html
import json
import sys
from pathlib import Path

from shared.state import all_versions, artifacts, load

TRACE = ("realized_by", "designed_by", "implemented_by", "traces_to")


def _envelope(run: Path, kind: str) -> dict:
    p = run / f"{kind}.json"
    return json.loads(p.read_text()) if p.exists() else {}


def _short(s, n=90):
    s = " ".join(str(s).split())
    return s if len(s) <= n else s[:n - 1] + "…"


def build(run_dir: str | Path) -> list[tuple[str, str, list]]:
    """Sections as (title, intro, rows); rows[0] is the header row, or rows is a list of plain lines."""
    run = Path(run_dir)
    versions = all_versions(run)
    issues, res = load(run, "issues"), load(run, "resolutions")
    cqs = {q["question_id"] if "question_id" in q else q.get("id"): q for q in load(run, "clarification_questions")}
    clf = {c["requirement_id"]: c for c in load(run, "classifications")}
    links = load(run, "trace_links")
    arts = artifacts(run)
    cov = (load(run, "coverage_report") or [None])[0]
    ev = (load(run, "artifact_evaluation") or [None])[0]
    impacts, changes = load(run, "change_impact"), load(run, "requirement_changes")
    names = {u["use_case_id"]: u["name"] for u in arts["use_cases"]}
    names.update({c["class_id"]: c["name"] for c in arts["classes"]})
    names.update({k["code_id"]: k["path"] for k in arts["code"]})
    out = []

    # who produced what
    prov = []
    for kind, label in (("issues", "M1 issues"), ("classifications", "M2 classification"),
                        ("resolutions", "M2 resolutions"), ("use_cases", "M4 design + code"),
                        ("coverage_report", "M3 traceability"), ("change_impact", "M3 change impact")):
        env = _envelope(run, kind)
        if env:
            prov.append([label, f"{kind}.json", env.get("generated_by", ""), str(len(env.get("items", [])))])
    if clf:
        p = next(iter(clf.values())).get("provenance") or {}
        prov.append(["S2 model", "classifications.json", f"{p.get('method')} · {p.get('model')}", ""])
    s4meta = (ev or {}).get("extensions", {}).get("run") if ev else None
    if s4meta:
        prov.append(["S4 model", "artifact_evaluation.json",
                     f"req2code condition {s4meta.get('condition')} · {s4meta.get('model')}"
                     + (" · MOCK LLM, not a result" if s4meta.get("mock") else ""), f"{s4meta.get('llm_calls')} LLM calls"])
    if cov:
        prov.append(["S3 method", "coverage_report.json", _short(cov.get("extensions", {}).get("inferred_links_note", ""), 80),
                     f"{cov.get('extensions', {}).get('inferred_links', 0)} inferred links"])
    out.append(("Components in this run", "", [["Step", "File", "Produced by / method", "Items"], *prov]))

    # requirements and their versions
    rows = [["Requirement version", "Status", "Text", "Classification"]]
    for v in versions:
        c = clf.get(v["ref"])
        cl = f"{c['category']}" + (f" · {c['quality_attribute']}" if c and c.get("quality_attribute") else "") if c else "–"
        rows.append([v["ref"], v.get("status", "active"), _short(v["text"], 110), cl])
    out.append(("Requirements and versions", "A refinement or change always creates a new version; old versions stay "
                "as superseded.", rows))

    # issues -> evidence -> resolution -> clarification question
    rows = [["Issue", "Requirement", "Type · attribute", "Evidence (verbatim)", "Resolution", "Question", "By"]]
    for i in issues:
        r = [x for x in res if x["issue_id"] == i["issue_id"]]
        q = [cqs.get(x) for x in i.get("clarification_question_ids", [])]
        rows.append([i["issue_id"], ", ".join(i["requirement_ids"]),
                     f"{i.get('category') or i['issue_type']} · {i.get('quality_attribute') or '–'}",
                     "; ".join(f"\"{e['quote']}\"" for e in i.get("evidence", [])) or "–",
                     ", ".join(f"{x['resolution_id']} ({x['resolution_type']})" for x in r) or "–",
                     "; ".join(_short(x.get("text") or x.get("question", ""), 70) for x in q if x) or "–",
                     f"{i.get('detected_by')} · {i.get('method')}"])
    out.append(("Issues, evidence and resolutions", "", rows))

    # full chains: one per requirement, following its versions v1 -> v2 -> ...
    def downstream(ref):
        steps, frontier, seen = [], [ref], set()
        while frontier:
            new = []
            for n in frontier:
                for l in links:
                    if l["source_id"] == n and l["link_type"] in TRACE[:3] and l["status"] in ("valid", "suspect") \
                            and l["target_id"] not in seen:
                        seen.add(l["target_id"]); new.append(l["target_id"])
            if new:
                steps.append("{" + ", ".join(new) + "}" if len(new) > 1 else new[0])
            frontier = new
        return steps

    lines = []
    for rid in dict.fromkeys(v["requirement_id"] for v in versions):
        segs = []
        for v in sorted((v for v in versions if v["requirement_id"] == rid), key=lambda v: v["version"]):
            seg = [v["ref"]]
            for i in issues:
                if v["ref"] in i["requirement_ids"]:
                    seg.append(i["issue_id"])
                    seg += [f"{e['evidence_id']} (\"{e['quote']}\")" for e in i.get("evidence", [])]
                    seg += [x["resolution_id"] for x in res if x["issue_id"] == i["issue_id"]]
            seg += downstream(v["ref"])
            chg = [c["change_id"] for c in changes if c["to_version"] == v["ref"]]
            if chg:
                seg[0] = f"[{chg[0]}] {v['ref']}" + ("" if len(seg) > 1 else " (artifacts not regenerated yet: see change impact)")
            segs.append(" → ".join(seg))
        lines.append(" ⇒ ".join(segs))
    out.append(("Full trace chains", "Requirement → issue → evidence → resolution → refined version → use case → "
                "classes → code; ⇒ = next version of the same requirement. Built only from trace_links.json and the objects' own references.", lines))

    # trace matrix
    rows = [["Requirement version", "Use cases", "Classes", "Code", "S3 candidate links (score)"]]
    for v in versions:
        ucs = [l["target_id"] for l in links if l["source_id"] == v["ref"] and l["link_type"] == "realized_by"]
        cls = sorted({l["target_id"] for l in links if l["source_id"] in ucs and l["link_type"] == "designed_by"})
        code = sorted({l["target_id"] for l in links if l["source_id"] in cls and l["link_type"] == "implemented_by"})
        cand = [f"{l['target_id']} ({l['score']})" for l in links if l["source_id"] == v["ref"] and l["created_by"] == "S3"]
        if ucs or cand or v.get("status") == "active":
            rows.append([v["ref"], ", ".join(f"{u} {names.get(u, '')}" for u in ucs) or "–",
                         ", ".join(names.get(c, c) for c in cls) or "–", ", ".join(code) or "–", ", ".join(cand) or "–"])
    out.append(("Trace matrix", "", rows))

    if cov:
        rows = [["Measure", "Value"], ["Requirements covered", f"{cov['requirements_covered']} of {cov['requirements_total']}"],
                ["Uncovered requirements", ", ".join(cov["uncovered_requirements"]) or "none"],
                ["Unsupported artifacts", ", ".join(f"{u['artifact_id']} ({u['reason']})" for u in cov["unsupported_artifacts"]) or "none"]]
        rows += [[f"coverage {k}", "–" if v is None else f"{v:.0%}"] for k, v in (cov.get("coverage") or {}).items()]
        rows += [[f"check {c['check']}" + (f" {c.get('requirement_id')}" if c.get("requirement_id") else ""),
                  ("passed" if c["passed"] else "FAILED") + (f" · {c['detail']}" if c.get("detail") else "")]
                 for c in cov.get("consistency_checks", [])]
        out.append(("Coverage and unsupported artifacts (M3)", "", rows))
    if ev:
        rows = [["Check", "Result"]] + [[c["check"], ("passed" if c["passed"] else "FAILED")
                                         + (f" · {c['detail']}" if c.get("detail") else "")]
                                        for c in ev.get("consistency_checks", [])]
        out.append(("Design and code consistency (M4)", "", rows))
    for imp in impacts:
        ch = next((c for c in changes if c["change_id"] == imp["change_id"]), {})
        rows = [["Artifact", "Type", "Impact", "Score", "Path", "Reason"]]
        rows += [[i["artifact_id"], i["artifact_type"], i["impact"], "–" if i["score"] is None else f"{i['score']:.2f}",
                  " → ".join(i["path"]), i["reason"]] for i in imp["impacted"]]
        out.append((f"Change impact {imp['change_id']}",
                    f"{ch.get('from_version')} → {ch.get('to_version')}: \"{ch.get('new_text')}\". "
                    f"{len(imp['links_marked_suspect'])} links marked suspect.", rows))

    diags = []
    for p in sorted(run.glob("*.json")):
        try:
            env = json.loads(p.read_text())
        except json.JSONDecodeError:
            continue
        for d in env.get("diagnostics", []) if isinstance(env, dict) else []:
            diags.append([p.name, d["component"], d["status"], d.get("requirement_id") or "–", d["message"]])
    if diags:
        out.append(("Diagnostics", "What a component did not assess or could not do.",
                    [["File", "Component", "Status", "Requirement", "Message"], *diags]))
    return out


def _mermaid(run: Path) -> str:
    links = [l for l in load(run, "trace_links") if l["link_type"] in ("has_issue", "resolved_by", "refined_to") + TRACE
             and not (l["created_by"] == "S3")]
    safe = lambda s: "n_" + "".join(ch if ch.isalnum() else "_" for ch in s)
    lines = ["flowchart LR"]
    for l in links:
        style = "-.->" if l["status"] == "suspect" else "-->"
        lines.append(f'  {safe(l["source_id"])}["{l["source_id"]}"] {style}|{l["link_type"]}| {safe(l["target_id"])}["{l["target_id"]}"]')
    return "\n".join(lines)


def write(run_dir: str | Path) -> tuple[Path, Path]:
    run = Path(run_dir)
    secs = build(run)
    md = [f"# Requirements-to-traceability report: `{run.name}`", "",
          "Generated from the shared JSON files of this run folder. Diagrams: `artifacts/diagrams/*.puml`; code: "
          "`artifacts/code/`.", ""]
    h = [f"<!DOCTYPE html><html><head><meta charset='utf-8'><title>{html.escape(run.name)}</title><style>"
         "body{font-family:Georgia,'Times New Roman',serif;max-width:1150px;margin:2em auto;padding:0 1em;color:#1b2430}"
         "table{border-collapse:collapse;width:100%;margin:.6em 0 1.6em;font-size:13px}"
         "th,td{border:1px solid #c9d6d6;padding:4px 6px;text-align:left;vertical-align:top}th{background:#0f4c5c;color:#fff}"
         "h2{color:#0f4c5c;border-bottom:2px solid #0f7c7a;padding-bottom:3px}code,pre{font-size:12px}"
         ".chain{font-family:monospace;font-size:12.5px;background:#eef4f4;padding:6px;margin:4px 0}</style></head><body>",
         f"<h1>Requirements-to-traceability report: {html.escape(run.name)}</h1>"]
    for title, intro, rows in secs:
        md += [f"## {title}", ""] + ([intro, ""] if intro else [])
        h.append(f"<h2>{html.escape(title)}</h2>" + (f"<p>{html.escape(intro)}</p>" if intro else ""))
        if rows and isinstance(rows[0], list):
            md += ["| " + " | ".join(rows[0]) + " |", "|" + "---|" * len(rows[0])]
            md += ["| " + " | ".join(str(c).replace("|", "\\|") for c in r) + " |" for r in rows[1:]]
            h.append("<table><tr>" + "".join(f"<th>{html.escape(c)}</th>" for c in rows[0]) + "</tr>"
                     + "".join("<tr>" + "".join(f"<td>{html.escape(str(c))}</td>" for c in r) + "</tr>" for r in rows[1:])
                     + "</table>")
        else:
            md += [f"- `{x}`" for x in rows] or ["(none)"]
            h += [f"<div class='chain'>{html.escape(x)}</div>" for x in rows]
        md.append("")
    mer = _mermaid(run)
    md += ["## Trace graph", "", "Dashed arrows = links marked suspect after the change.", "", "```mermaid", mer, "```", ""]
    for name in ("use_cases", "classes"):
        p = run / "artifacts" / "diagrams" / f"{name}.puml"
        if p.exists():
            md += [f"## {name.replace('_', ' ').title()} diagram (PlantUML)", "", "```plantuml", p.read_text().strip(), "```", ""]
            h.append(f"<h2>{name.replace('_', ' ').title()} diagram (PlantUML source)</h2><pre>{html.escape(p.read_text())}</pre>")
    h.append("<h2>Trace graph (Mermaid source)</h2><pre>" + html.escape(mer) + "</pre></body></html>")
    (run / "REPORT.md").write_text("\n".join(md), encoding="utf-8")
    (run / "report.html").write_text("".join(h), encoding="utf-8")
    return run / "REPORT.md", run / "report.html"


if __name__ == "__main__":
    print(*write(sys.argv[1]), sep="\n")
