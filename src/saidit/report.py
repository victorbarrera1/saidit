"""Turn a check Report into terminal text, Markdown or JSON."""

from __future__ import annotations

import json
import os
import sys

from saidit.check import MISMATCH, SUPPORTED, UNSUPPORTED, WEAK, Report, Result
from saidit.transcript import format_time

ICONS = {SUPPORTED: "✓", MISMATCH: "≠", WEAK: "~", UNSUPPORTED: "✗"}
COLORS = {SUPPORTED: "32", MISMATCH: "33", WEAK: "36", UNSUPPORTED: "31"}
TITLES = {
    SUPPORTED: "backed by the transcript",
    MISMATCH: "a detail differs",
    WEAK: "only partly backed",
    UNSUPPORTED: "not found in the transcript",
}


def use_color(stream=sys.stdout) -> bool:
    if os.environ.get("NO_COLOR"):
        return False
    if os.environ.get("FORCE_COLOR"):
        return True
    return hasattr(stream, "isatty") and stream.isatty()


def paint(text: str, code: str, color: bool) -> str:
    return f"\033[{code}m{text}\033[0m" if color else text


def _place(speaker: str | None, start: float | None) -> str:
    parts = [p for p in (speaker, format_time(start) if start is not None else None) if p]
    return ", ".join(parts) or "transcript"


def _where(result: Result) -> str:
    ev = result.evidence
    return _place(ev.speaker, ev.start) if ev else ""


def summary_line(report: Report) -> str:
    total = len(report.results)
    parts = [
        f"{report.count(v)} {TITLES[v]}" for v in (SUPPORTED, MISMATCH, WEAK, UNSUPPORTED) if report.count(v)
    ]
    return f"{total} claims checked: " + ", ".join(parts) if parts else "No claims found in the notes."


def text(report: Report, color: bool = False, show_supported: bool = True) -> str:
    lines: list[str] = []
    for result in report.results:
        if result.verdict == SUPPORTED and not show_supported:
            continue
        icon = paint(ICONS[result.verdict], COLORS[result.verdict], color)
        kind = paint(f"[{result.claim.label}]", "90", color)
        lines.append(f"{icon} {kind} {result.claim.text}")
        for problem in result.problems:
            lines.append(f"    {paint('! ' + problem, '33', color)}")
        if result.evidence and result.verdict != UNSUPPORTED:
            where = paint(_where(result), "35", color)
            lines.append(f"    {where}: “{result.evidence.text}”")
        elif result.verdict == UNSUPPORTED:
            unsaid = f" (never said: {', '.join(result.unsaid[:4])})" if result.unsaid else ""
            lines.append(f"    {paint('nobody said this in the meeting' + unsaid, '31', color)}")
        if result.warnings:
            lines.append(f"    {paint('? ' + ', '.join(result.warnings), '90', color)}")
    if report.missed:
        lines.append("")
        lines.append(paint("Said in the meeting but missing from the notes:", "1;33", color))
        for seg in report.missed:
            where = paint(_place(seg.speaker, seg.start), "35", color)
            lines.append(f"  + {where}: “{seg.text}”")
    lines.append("")
    lines.append(paint(summary_line(report), "1", color))
    return "\n".join(lines) + "\n"


def markdown(report: Report) -> str:
    out = ["# saidit report", "", summary_line(report), "", "| | Claim | Evidence |", "|---|---|---|"]
    for r in report.results:
        evidence = ""
        if r.evidence and r.verdict != UNSUPPORTED:
            evidence = f"**{_where(r)}**: “{r.evidence.text}”"
        notes = "; ".join(r.problems + [f"_{w}_" for w in r.warnings])
        if notes:
            evidence = (evidence + "<br>" if evidence else "") + notes
        if r.verdict == UNSUPPORTED and not r.problems:
            unsaid = f" (never said: {', '.join(r.unsaid[:4])})" if r.unsaid else ""
            evidence = "not found in the transcript" + unsaid + (f"<br>{notes}" if notes else "")
        cell = r.claim.text.replace("|", "\\|")
        evidence = evidence.replace("|", "\\|")
        out.append(f"| {ICONS[r.verdict]} | **{r.claim.label}**: {cell} | {evidence} |")
    if report.missed:
        out += ["", "## Said in the meeting but missing from the notes", ""]
        for seg in report.missed:
            out.append(f"- **{_place(seg.speaker, seg.start)}**: “{seg.text}”")
    return "\n".join(out) + "\n"


def as_json(report: Report) -> str:
    data = {
        "summary": {v: report.count(v) for v in (SUPPORTED, MISMATCH, WEAK, UNSUPPORTED)},
        "claims": [
            {
                "line": r.claim.line,
                "kind": r.claim.kind,
                "text": r.claim.text,
                "owner": r.claim.owner,
                "verdict": r.verdict,
                "score": r.score,
                "problems": r.problems,
                "warnings": r.warnings,
                "never_said": r.unsaid,
                "evidence": None
                if not r.evidence
                else {"text": r.evidence.text, "start": r.evidence.start, "speaker": r.evidence.speaker},
            }
            for r in report.results
        ],
        "missed": [{"text": s.text, "speaker": s.speaker, "start": s.start} for s in report.missed],
        "speakers": report.people,
        "transcript_words": report.transcript_words,
    }
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"
