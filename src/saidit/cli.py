"""Command line interface: saidit check | clean | prompt."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from saidit import __version__, report
from saidit.check import VERDICTS, check
from saidit.notes import parse as parse_notes
from saidit.transcript import load, render, speakers

PROMPT = """Write the minutes of this meeting from the transcript below.

Rules:
- Use three sections: "Summary", "Decisions" and "Action items".
- One bullet per decision or action item. Keep the words people actually used.
- Each action item starts with the owner's name and a colon, and ends with the due date
  exactly as it was said ("by Thursday"). If nobody took it, write "Owner: none".
  If no date was said, write "no date".
- Do not add anything that was not said. Do not round or convert numbers.
- After each bullet, add the timestamp where it was said, like [12:34].

Transcript:
"""


def _read_notes(value: str) -> str:
    if value == "-":
        return sys.stdin.read()
    return Path(value).read_text(encoding="utf-8-sig")


def cmd_check(args: argparse.Namespace) -> int:
    segments = load(args.transcript)
    if not segments:
        print(f"saidit: no text found in {args.transcript}", file=sys.stderr)
        return 2
    people = speakers(segments) + list(args.person or [])
    claims = parse_notes(_read_notes(args.notes), people)
    result = check(claims, segments, strict=args.strict, loose=args.loose)
    if args.format == "json":
        out = report.as_json(result)
    elif args.format == "md":
        out = report.markdown(result)
    else:
        out = report.text(result, color=report.use_color(), show_supported=not args.problems_only)
    sys.stdout.write(out)
    fail_on = {v.strip() for v in args.fail_on.split(",") if v.strip()}
    unknown = fail_on - set(VERDICTS) - {"missed", "none"}
    if unknown:
        print(f"saidit: unknown --fail-on value: {', '.join(sorted(unknown))}", file=sys.stderr)
        return 2
    failed = any(r.verdict in fail_on for r in result.results) or ("missed" in fail_on and result.missed)
    return 1 if failed else 0


def cmd_clean(args: argparse.Namespace) -> int:
    segments = load(args.transcript)
    out = render(segments, timestamps=not args.no_timestamps)
    sys.stdout.write(out)
    before = len(Path(args.transcript).read_text(encoding="utf-8-sig", errors="replace"))
    print(
        f"saidit: {len(segments)} segments, {len(speakers(segments))} speakers, "
        f"{before:,} -> {len(out):,} characters (~{len(out) // 4:,} tokens)",
        file=sys.stderr,
    )
    return 0


def cmd_prompt(args: argparse.Namespace) -> int:
    sys.stdout.write(PROMPT)
    if args.transcript:
        sys.stdout.write("\n" + render(load(args.transcript)))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="saidit",
        description="Check AI meeting notes against the transcript.",
    )
    parser.add_argument("--version", action="version", version=f"saidit {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("check", help="check notes against a transcript")
    p.add_argument("transcript", help="transcript file: .vtt, .srt, .json or .txt")
    p.add_argument("notes", help="the AI notes (Markdown or text), or - for stdin")
    p.add_argument("--format", choices=["text", "md", "json"], default="text")
    p.add_argument(
        "--fail-on",
        default="unsupported,mismatch",
        help="verdicts that make the exit code 1 (supported, mismatch, weak, unsupported, missed, none)",
    )
    p.add_argument("--problems-only", action="store_true", help="hide claims that are fully backed")
    p.add_argument("--person", action="append", help="extra participant name (repeatable)")
    p.add_argument("--strict", type=float, default=0.6, help="score needed for 'supported' (default 0.6)")
    p.add_argument("--loose", type=float, default=0.35, help="score below which a claim is 'unsupported'")
    p.set_defaults(func=cmd_check)

    p = sub.add_parser("clean", help="print a compact speaker-by-speaker transcript for chatbots")
    p.add_argument("transcript")
    p.add_argument("--no-timestamps", action="store_true")
    p.set_defaults(func=cmd_clean)

    p = sub.add_parser("prompt", help="print a prompt that makes AI minutes easy to check")
    p.add_argument("transcript", nargs="?", help="append this transcript, cleaned")
    p.set_defaults(func=cmd_prompt)
    return parser


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")  # ✓ and “quotes” on old Windows consoles
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except FileNotFoundError as error:
        print(f"saidit: {error.filename}: file not found", file=sys.stderr)
        return 2
    except BrokenPipeError:
        return 0
