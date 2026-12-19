"""Single pipeline shared by the web app and command line."""
from datetime import datetime, timezone
from itertools import groupby
from pathlib import Path
from uuid import uuid4

from .checks import scan
from .diff import parse
from .integrations import github_pr, model_review, MODEL

SAMPLE = Path(__file__).resolve().parents[1] / "examples" / "checkout.diff"


def review(kind="sample", value="", title="", ai=False):
    notes = []
    if kind == "github":
        patch, meta, notes = github_pr(value)
    elif kind == "sample":
        patch = SAMPLE.read_text(encoding="utf-8")
        meta = dict(kind="sample", repo="northstar/checkout", number="128",
                    title="Add bulk discounts at checkout", head="feat/bulk-discounts", base="main")
    else:
        patch = value
        meta = dict(kind="diff", repo="Local diff", title=title.strip() or "Untitled change")
    rows, hints = parse(patch)
    notes.extend(hints)
    findings = scan(rows)
    used_ai = False
    if ai:
        ai_findings, warnings, used_ai = model_review(rows, findings)
        findings.extend(ai_findings)
        notes.extend(warnings)
    findings.sort(key=lambda x: (["high", "medium", "low"].index(x["severity"]), x["path"], x["line"]))
    if len(findings) > 100:
        notes.append(f"Showing the first 100 of {len(findings)} findings. Split the diff to inspect the rest.")
        findings = findings[:100]
    blocks = {n: list(g) for n, g in groupby(rows, key=lambda r: r.hunk)}
    lookup = {(r.path, r.line): (b, i) for b in blocks.values() for i, r in enumerate(b) if r.kind == "+"}
    for i, f in enumerate(findings):
        block, pos = lookup[f["path"], f["line"]]
        f["id"], f["status"] = i, "open"
        f["context"] = [[r.line, r.kind, r.text[:450]] for r in block[max(0, pos-3):pos+5]]
    files = sorted({r.path for r in rows if r.kind == "+"})
    return dict(**meta, id=uuid4().hex, created=datetime.now(timezone.utc).isoformat(),
                files=files, additions=sum(r.kind == "+" for r in rows),
                deletions=sum(r.kind == "-" for r in rows), findings=findings, notes=notes,
                model=MODEL if used_ai else None, ai_requested=ai)


def markdown(data):
    def quote(value):
        return "\n".join("> " + s for s in str(value).replace("<", "&lt;").replace(">", "&gt;").split("\n"))
    def code(value):
        return "\n".join("    " + s for s in str(value).split("\n"))
    lines = ["# CodeLens review", "", code(data["title"]), "", quote(data["repo"] + (" #" + data["number"] if data.get("number") else "")),
             "", f"{len(data['files'])} files with additions · +{data['additions']} / -{data['deletions']} · {len(data['findings'])} findings",
             "", "Engine: built-in checks" + (" and " + data["model"] if data["model"] else " only"), ""]
    if data.get("sha"):
        lines += ["Head commit", "", code(data["sha"]), ""]
    for note in data["notes"]:
        lines.extend([quote(note), ""])
    for f in data["findings"]:
        lines += [f"## {f['severity'].title()} · {f['rule']} · {f['status']}", "", code(f["title"]), "",
                  code(f"{f['path']}:{f['line']}"), "", code(f["why"]), "", "**Suggested fix**", "", code(f["fix"]),
                  "", "**Test draft**" if f["source"] == "AI" else "**Test idea**", "", code(f["test"]), ""]
    lines.append("Review suggestions manually. CodeLens did not execute the patch or run the suggested tests.")
    return "\n".join(lines) + "\n"
