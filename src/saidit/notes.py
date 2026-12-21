"""Split AI meeting notes into claims: decisions, action items and statements."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from saidit.text import dates, fold, numbers, tokens

ACTION_SECTION = re.compile(
    r"action|next step|to-?do|follow[- ]?up|task|owner|pendiente|tarea|accion|proximos pasos|compromiso|encargo",
)
DECISION_SECTION = re.compile(r"decision|decided|agreed|agreement|outcome|resolution|acuerdo|decisi|resoluci")
SKIP_SECTION = re.compile(r"attendee|participant|present|asistente|participante|agenda\b|duration|duracion")
META_LINE = re.compile(
    r"^(date|fecha|time|hora|duration|duracion|attendees|participants|asistentes|location|lugar)\s*:", re.I
)
BULLET = re.compile(r"^\s*(?:[-*•+]|\d{1,2}[.)])\s+(?:\[[ xX]\]\s*)?")
CHECKBOX = re.compile(r"^\s*(?:[-*•+]\s+)?\[[ xX]\]\s*")
HEADING = re.compile(
    r"^\s*(?:#{1,6}\s+(?P<h1>.+?)\s*#*\s*$|\*\*(?P<h2>[^*]+?)\*\*:?\s*$|(?P<h3>[A-ZÁÉÍÓÚÑ][^.!?]{1,40}):\s*$)"
)
ACTION_WORDS = re.compile(
    r"\b(will|to send|to share|to prepare|to follow up|to draft|to review|to schedule|to update|is going to|"
    r"action item|todo|owner|assigned|va a|van a|se encarga|se compromete|enviara|preparara|revisara|"
    r"queda encargad|responsable)\b",
    re.I,
)
DECISION_WORDS = re.compile(
    r"\b(decided|agreed|approved|chose|will go with|settled on|signed off|decidi|acord|aprob|se eligio|quedamos)",
    re.I,
)
OWNER_LABEL = re.compile(
    r"(?:owner|assignee|responsable|encargad[oa])\s*[:=]\s*@?(?P<name>[\w.' -]{2,40}?)\s*(?:[,;)\]]|$)", re.I
)
AT_NAME = re.compile(r"@(?P<name>[A-Za-zÀ-ÿ][\w.-]{1,30})")
LEAD_NAME = re.compile(
    r"^(?:\*\*)?(?P<name>[A-ZÁÉÍÓÚÑ][\wÁÉÍÓÚÑáéíóúñ.'-]+(?:\s+[A-ZÁÉÍÓÚÑ][\wáéíóúñ.'-]+){0,2})(?:\*\*)?"
    r"\s*(?::|[-–—]\s|\s+(?:will|to|is going to|should|va a|se encarga|enviar|preparar|revisar|debe)\b)"
)
SENTENCE = re.compile(r"(?<=[.!?])\s+(?=[A-ZÁÉÍÓÚÑ¿¡\"“])")


@dataclass
class Claim:
    text: str
    kind: str  # "action", "decision" or "statement"
    line: int
    section: str = ""
    owner: str | None = None
    dates: set[str] = field(default_factory=set)
    numbers: set[float] = field(default_factory=set)

    @property
    def label(self) -> str:
        return {"action": "action item", "decision": "decision"}.get(self.kind, "statement")


def _clean(text: str) -> str:
    text = CHECKBOX.sub("", text)
    text = BULLET.sub("", text)
    text = re.sub(r"\*\*|__|`", "", text)
    text = re.sub(r"\[(\d{1,2}:\d{2}(?::\d{2})?)\]", "", text)  # timestamps the AI added itself
    return " ".join(text.split()).strip()


def find_owner(text: str, people: list[str]) -> str | None:
    """Who the claim assigns the work to, if anyone."""
    m = OWNER_LABEL.search(text)
    if m:
        return m.group("name").strip()
    m = AT_NAME.search(text)
    if m:
        return m.group("name")
    folded = fold(text)
    for person in sorted(people, key=len, reverse=True):
        first = fold(person).split()[0]
        if len(first) < 3:
            continue
        if re.search(rf"\b{re.escape(fold(person))}\b", folded) or re.search(
            rf"\b{re.escape(first)}\b", folded
        ):
            return person
    m = LEAD_NAME.match(text)
    if not m or m.group("name").split()[0].lower() in {
        "we",
        "the",
        "team",
        "everyone",
        "all",
        "todos",
        "equipo",
    }:
        return None
    if people and not re.match(r"^\S+(?:\s+\S+){0,2}\s*(?::|[-–—]\s)", text):
        # with a known list of speakers, "Pricing will..." is a sentence, not a person
        return None
    return m.group("name")


def _kind(text: str, section_kind: str, people: list[str]) -> str:
    if section_kind in ("action", "decision"):
        return section_kind
    if re.match(r"^\s*(?:[-*•+]\s+)?\[[ xX]\]", text) or re.match(
        r"^\s*(action|todo|ai)\s*:", _clean(text), re.I
    ):
        return "action"
    if DECISION_WORDS.search(text):
        return "decision"
    if ACTION_WORDS.search(text) and find_owner(_clean(text), people):
        # "Pricing will stay at $49" is not a task; "Marta will draft it" is
        return "action"
    return "statement"


def parse(notes: str, people: list[str] | None = None, min_tokens: int = 3) -> list[Claim]:
    people = people or []
    claims: list[Claim] = []
    section, section_kind = "", "statement"
    for number, raw in enumerate(notes.splitlines(), start=1):
        if not raw.strip() or re.fullmatch(r"\s*[-=*_]{3,}\s*", raw):
            continue
        heading = HEADING.match(raw)
        if heading and not BULLET.match(raw):
            section = (heading.group("h1") or heading.group("h2") or heading.group("h3")).strip()
            folded = fold(section)
            if SKIP_SECTION.search(folded):
                section_kind = "skip"
            elif DECISION_SECTION.search(folded):
                section_kind = "decision"
            elif ACTION_SECTION.search(folded):
                section_kind = "action"
            else:
                section_kind = "statement"
            continue
        if section_kind == "skip" or META_LINE.match(_clean(raw)):
            continue
        is_bullet = bool(BULLET.match(raw) or CHECKBOX.match(raw))
        cleaned = _clean(raw)
        pieces = [cleaned] if is_bullet else [p for p in SENTENCE.split(cleaned) if p]
        for piece in pieces:
            piece = re.sub(r"^(action|todo|ai|decision|acuerdo|tarea)\s*:\s*", "", piece, flags=re.I)
            if len(tokens(piece)) < min_tokens:
                continue
            kind = _kind(raw if is_bullet else piece, section_kind, people)
            claims.append(
                Claim(
                    text=piece,
                    kind=kind,
                    line=number,
                    section=section,
                    owner=find_owner(piece, people) if kind == "action" else None,
                    dates=dates(piece),
                    numbers=numbers(piece),
                )
            )
    return claims
