"""Read meeting transcripts in the formats people actually export.

Supported: WebVTT (Teams, Zoom, Meet, YouTube auto captions), SRT, JSON
(a list of segments, or ``{"segments": [...]}``), and plain text exports such
as Zoom, Otter, Google Meet or a pasted ``Name: text`` log.

Everything becomes a list of :class:`Segment` (start time in seconds when the
format has one, speaker when it has one, and the text).
"""

from __future__ import annotations

import html
import json
import re
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Segment:
    text: str
    speaker: str | None = None
    start: float | None = None

    @property
    def stamp(self) -> str:
        return format_time(self.start)


def format_time(seconds: float | None) -> str:
    if seconds is None:
        return "--:--"
    total = int(seconds)
    hours, rest = divmod(total, 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours}:{minutes:02d}:{secs:02d}" if hours else f"{minutes:02d}:{secs:02d}"


TIME = r"\d{1,2}:\d{2}(?::\d{2})?(?:[.,]\d{1,3})?"
CUE = re.compile(rf"^\s*(?P<start>{TIME})\s*-->\s*(?P<end>{TIME})", re.M)
VOICE = re.compile(r"<v(?:\.[^ >]*)?\s+([^>]+)>")
TAG = re.compile(r"<[^>]+>")
TS_SPEAKER_TEXT = re.compile(
    rf"^\[?\(?(?P<ts>{TIME})\)?\]?\s*[-–]?\s*(?P<sp>[^:\[\]]{{1,48}}?):\s*(?P<text>.*)$"
)
ZOOM_HEADER = re.compile(rf"^\[(?P<sp>[^\]]{{1,48}})\]\s+(?P<ts>{TIME})\s*$")
SPEAKER_TS_HEADER = re.compile(
    rf"^(?P<sp>[^\d:\[\]][^:\[\]]{{0,47}}?)\s*(?:\s{{2,}}|\t|\s[-–|]\s|\s\(|\s)\(?(?P<ts>{TIME})\)?\s*$"
)
TS_ONLY = re.compile(rf"^\[?\(?(?P<ts>{TIME})\)?\]?\s*$")
SPEAKER_TEXT = re.compile(r"^(?P<sp>[^:]{1,48}?):\s+(?P<text>\S.*)$")
TS_TEXT = re.compile(rf"^\[?\(?(?P<ts>{TIME})\)?\]?\s+(?P<text>\S.*)$")


def parse_time(value: str) -> float:
    value = value.replace(",", ".")
    parts = value.split(":")
    seconds = 0.0
    for part in parts:
        seconds = seconds * 60 + float(part)
    return seconds


PARTICLES = {
    "de",
    "del",
    "la",
    "las",
    "los",
    "van",
    "von",
    "da",
    "das",
    "do",
    "dos",
    "di",
    "du",
    "le",
    "y",
    "e",
    "bin",
    "al",
}


def plausible_speaker(name: str) -> bool:
    name = name.strip()
    if not name or len(name) > 48 or not name[0].isalpha():
        return False
    words = name.split()
    if len(words) > 5:
        return False
    if any(not (w[0].isupper() or w[0].isdigit() or w.lower() in PARTICLES) for w in words[1:]):
        return False
    if any(ch in name for ch in '.?!;"“”'):
        # "Dr." or "Jr." are fine, sentences are not
        if not re.fullmatch(r"[\w .'-]+", name) or name.count(".") > 2:
            return False
    return True


def load(path: str | Path) -> list[Segment]:
    """Read a transcript file, detecting its format from content and extension."""
    path = Path(path)
    text = path.read_text(encoding="utf-8-sig", errors="replace")
    return parse(text, hint=path.suffix.lower())


def parse(text: str, hint: str = "") -> list[Segment]:
    stripped = text.lstrip()
    if hint == ".json" or stripped.startswith(("[", "{")):
        try:
            return parse_json(json.loads(text))
        except (json.JSONDecodeError, TypeError, KeyError):
            pass
    if (
        stripped.startswith("WEBVTT")
        or hint == ".vtt"
        or (hint != ".txt" and CUE.search(text) and "-->" in text)
    ):
        return parse_cues(text)
    return parse_plain(text)


def parse_json(data) -> list[Segment]:
    if isinstance(data, dict):
        for key in ("segments", "transcript", "meeting_transcripts", "utterances", "results"):
            if isinstance(data.get(key), list):
                data = data[key]
                break
        else:
            raise KeyError("no list of segments found")
    segments: list[Segment] = []
    for item in data:
        if isinstance(item, str):
            segments.append(Segment(item))
            continue
        content = item.get("text") or item.get("content") or item.get("transcript") or ""
        speaker = item.get("speaker") or item.get("speaker_name") or item.get("name")
        start = item.get("start") if item.get("start") is not None else item.get("start_time")
        if isinstance(start, str):
            start = parse_time(start) if re.fullmatch(TIME, start) else float(start)
        if content.strip():
            segments.append(Segment(" ".join(content.split()), str(speaker) if speaker else None, start))
    return segments


def _clean_cue_line(line: str) -> tuple[str | None, str]:
    speaker = None
    voice = VOICE.search(line)
    if voice:
        speaker = voice.group(1).strip()
    line = html.unescape(TAG.sub("", line)).strip()
    return speaker, line


def parse_cues(text: str) -> list[Segment]:
    """WebVTT or SRT. Removes the rolling duplicates of YouTube auto captions."""
    segments: list[Segment] = []
    recent: list[str] = []
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        match = CUE.match(lines[i])
        if not match:
            i += 1
            continue
        start = parse_time(match.group("start"))
        i += 1
        body: list[str] = []
        while i < len(lines) and lines[i].strip() and not CUE.match(lines[i]):
            body.append(lines[i])
            i += 1
        for raw in body:
            speaker, line = _clean_cue_line(raw)
            if not line:
                continue
            if speaker is None:
                plain = SPEAKER_TEXT.match(line)
                if plain and plausible_speaker(plain.group("sp")):
                    speaker, line = plain.group("sp").strip(), plain.group("text").strip()
            if line in recent:
                continue
            if recent and line.startswith(recent[-1]) and segments and segments[-1].speaker == speaker:
                # progressive captions: "we should" -> "we should ship it"
                segments[-1].text = line
                recent[-1] = line
                continue
            segments.append(Segment(line, speaker, start))
            recent = (recent + [line])[-3:]
    return segments


def parse_plain(text: str) -> list[Segment]:
    segments: list[Segment] = []
    pending_speaker: str | None = None
    pending_time: float | None = None
    open_block = False

    def add(content: str, speaker: str | None, start: float | None) -> None:
        segments.append(Segment(content.strip(), speaker, start))

    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            open_block = False
            continue
        m = TS_SPEAKER_TEXT.match(line)
        if m and plausible_speaker(m.group("sp")):
            add(m.group("text"), m.group("sp").strip(), parse_time(m.group("ts")))
            pending_speaker, pending_time, open_block = None, None, True
            continue
        m = ZOOM_HEADER.match(line) or SPEAKER_TS_HEADER.match(line)
        if m and plausible_speaker(m.group("sp")):
            pending_speaker, pending_time, open_block = (
                m.group("sp").strip(),
                parse_time(m.group("ts")),
                False,
            )
            continue
        m = TS_ONLY.match(line)
        if m:
            pending_time, open_block = parse_time(m.group("ts")), False
            continue
        m = SPEAKER_TEXT.match(line)
        if m and plausible_speaker(m.group("sp")) and pending_speaker is None:
            add(m.group("text"), m.group("sp").strip(), pending_time)
            pending_time, open_block = None, True
            continue
        m = TS_TEXT.match(line)
        if m and pending_speaker is None:
            add(m.group("text"), None, parse_time(m.group("ts")))
            open_block = True
            continue
        if pending_speaker is not None or pending_time is not None:
            add(line, pending_speaker, pending_time)
            pending_speaker, pending_time, open_block = None, None, True
            continue
        if open_block and segments:
            segments[-1].text += " " + line
        else:
            add(line, segments[-1].speaker if segments else None, None)
            open_block = True
    return [s for s in segments if s.text]


def passages(segments: list[Segment], max_words: int = 60) -> list[Segment]:
    """Merge consecutive segments of the same speaker into passages of up to max_words."""
    out: list[Segment] = []
    for seg in segments:
        if (
            out
            and out[-1].speaker == seg.speaker
            and len(out[-1].text.split()) + len(seg.text.split()) <= max_words
        ):
            out[-1].text += " " + seg.text
            if out[-1].start is None:
                out[-1].start = seg.start
        else:
            out.append(Segment(seg.text, seg.speaker, seg.start))
    return out


def speakers(segments: list[Segment]) -> list[str]:
    seen: dict[str, None] = {}
    for seg in segments:
        if seg.speaker:
            seen.setdefault(seg.speaker, None)
    return list(seen)


def render(segments: list[Segment], timestamps: bool = True) -> str:
    """Compact speaker-turn text, good for pasting into a chatbot."""
    lines = []
    for seg in passages(segments, max_words=10_000):
        prefix = f"[{seg.stamp}] " if timestamps and seg.start is not None else ""
        who = f"{seg.speaker}: " if seg.speaker else ""
        lines.append(f"{prefix}{who}{seg.text}")
    return "\n".join(lines) + "\n"
