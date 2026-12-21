"""Match each claim of the notes to the part of the transcript that backs it."""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass, field

from saidit.notes import Claim
from saidit.text import dates, fold, number_tokens, numbers, stem, tokens, words
from saidit.transcript import Segment, passages, speakers

SUPPORTED = "supported"
MISMATCH = "mismatch"
WEAK = "weak"
UNSUPPORTED = "unsupported"
VERDICTS = (SUPPORTED, MISMATCH, WEAK, UNSUPPORTED)

COMMITMENT = re.compile(
    r"\b(i'?ll|i will|i can (?:have|send|do|take|get)|let me|i'?m going to|i am going to|i'?ll take|"
    r"leave it with me|i'?ll handle|voy a|me encargo|yo me encargo|lo hago yo|te lo env[ií]o|"
    r"le env[ií]o|quedo con|me comprometo)\b",
    re.I,
)

DATE_NAMES = {
    "mon": "Monday", "tue": "Tuesday", "wed": "Wednesday", "thu": "Thursday", "fri": "Friday",
    "sat": "Saturday", "sun": "Sunday", "today": "today", "tomorrow": "tomorrow", "next-week": "next week",
    "end-week": "end of the week", "end-month": "end of the month", "next-month": "next month",
    "next-quarter": "next quarter",
}  # fmt: skip


def date_name(key: str) -> str:
    if key.startswith("month-"):
        import calendar

        return calendar.month_name[int(key.split("-")[1])]
    if key.startswith("date-"):
        _, a, b = key.split("-")
        return f"{a}/{b}"
    return DATE_NAMES.get(key, key)


def number_name(value: float) -> str:
    return f"{int(value):,}" if value == int(value) else f"{value:g}"


@dataclass
class Evidence:
    text: str
    start: float | None
    speaker: str | None
    first: int
    last: int
    anchor: int = 0


@dataclass
class Result:
    claim: Claim
    verdict: str
    score: float
    evidence: Evidence | None = None
    problems: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    unsaid: list[str] = field(default_factory=list)


@dataclass
class Report:
    results: list[Result]
    missed: list[Segment]
    transcript_words: int
    people: list[str]

    def count(self, verdict: str) -> int:
        return sum(1 for r in self.results if r.verdict == verdict)


class Index:
    def __init__(self, segments: list[Segment], max_words: int = 60):
        self.passages = passages(segments, max_words=max_words)
        self.people = speakers(segments)
        self.name_tokens = {stem(w) for p in self.people for w in words(p)}
        self.tokens = [
            set(tokens(p.text)) | set(number_tokens(p.text)) | self._speaker_tokens(p) for p in self.passages
        ]
        df: Counter[str] = Counter()
        for toks in self.tokens:
            df.update(toks)
        n = max(len(self.passages), 1)
        self.idf = {t: math.log(1 + n / c) for t, c in df.items()}
        self.default_idf = math.log(1 + n)

    def _speaker_tokens(self, p: Segment) -> set[str]:
        return {stem(w) for w in words(p.speaker)} if p.speaker else set()

    def said(self, token: str) -> bool:
        return token in self.idf

    def weight(self, token: str) -> float:
        return self.idf.get(token, self.default_idf)

    def window(self, first: int, last: int) -> tuple[set[str], str]:
        toks: set[str] = set()
        for k in range(first, last + 1):
            toks |= self.tokens[k]
        text = " ".join(self.passages[k].text for k in range(first, last + 1))
        return toks, text

    def best(self, claim_tokens: list[str], span: int = 3) -> tuple[float, int, int]:
        wanted = set(claim_tokens)
        # numbers help when they match but do not count against a claim when they don't:
        # a wrong number is reported as a mismatch, not as a missing match
        plain = {t for t in wanted if not t.startswith("#")}
        total = sum(self.weight(t) for t in plain)
        if not wanted or not self.passages:
            return 0.0, 0, 0
        if not total:
            total = 0.0
        # cheap prefilter: passages sharing at least one rare-ish token
        best = (0.0, 0, 0)
        for i in range(len(self.passages)):
            if not (self.tokens[i] & wanted):
                continue
            for size in range(1, span + 1):
                lo = max(0, i - size + 1)
                for first in range(lo, i + 1):
                    last = min(len(self.passages) - 1, first + size - 1)
                    toks, _ = self.window(first, last)
                    hit = sum(self.weight(t) for t in wanted & toks)
                    bonus = sum(self.weight(t) for t in (wanted - plain) & toks)
                    score = hit / (total + bonus) - 0.02 * (last - first) if total + bonus else 0.0
                    if score > best[0] + 1e-9:
                        best = (score, first, last)
        return best


def _quote(
    index: Index, first: int, last: int, claim_tokens: set[str], owner: str | None = None, limit: int = 220
) -> Evidence:
    # the passage with most matched words is the anchor; the owner speaking wins a tie
    owner_keys = {stem(w) for w in words(owner)} if owner else set()

    def key(k: int) -> tuple[float, int]:
        bonus = 0.5 if owner_keys and owner_keys & index._speaker_tokens(index.passages[k]) else 0.0
        return (len(index.tokens[k] & claim_tokens) + bonus, -k)

    position = max(range(first, last + 1), key=key)
    anchor = index.passages[position]
    text = anchor.text
    if len(text) > limit:
        found = [m.start() for t in claim_tokens for m in re.finditer(re.escape(t), fold(text))]
        center = sorted(found)[len(found) // 2] if found else 0
        lo = max(0, center - limit // 2)
        hi = min(len(text), lo + limit)
        lo = max(0, hi - limit)
        text = ("…" if lo else "") + text[lo:hi].strip() + ("…" if hi < len(text) else "")
    return Evidence(
        text=text, start=anchor.start, speaker=anchor.speaker, first=first, last=last, anchor=position
    )


def _owner_present(owner: str, index: Index, anchor: int) -> bool:
    """The owner said it, is named in it, or was asked right before ("Ben, can you...?")."""
    keys = {stem(w) for w in words(owner)}
    here = index.passages[anchor]
    if keys & ({stem(w) for w in words(here.speaker or "")} | {stem(w) for w in words(here.text)}):
        return True
    if anchor > 0 and keys & {stem(w) for w in words(index.passages[anchor - 1].text)}:
        return True
    return False


def check_claim(claim: Claim, index: Index, strict: float = 0.6, loose: float = 0.35) -> Result:
    content = tokens(claim.text, summary=True) or tokens(claim.text)
    claim_tokens = [t for t in content if t not in index.name_tokens] or content
    claim_tokens += number_tokens(claim.text)
    score, first, last = index.best(claim_tokens)
    result = Result(claim=claim, verdict=UNSUPPORTED, score=round(max(score, 0.0), 3))
    if claim.kind == "action":
        if not claim.owner:
            result.warnings.append("no owner")
        if not claim.dates:
            result.warnings.append("no due date")
    # words of the claim that nobody said anywhere in the meeting
    original = {}
    for w in words(claim.text):
        original.setdefault(stem(w), w)
    unsaid = [t for t in dict.fromkeys(claim_tokens) if not index.said(t) and not t.startswith("#")]
    result.unsaid = [original.get(t, t) for t in unsaid]
    total = sum(index.weight(t) for t in set(claim_tokens)) or 1.0
    unsaid_share = sum(index.weight(t) for t in unsaid) / total
    if score < loose or (score < strict and unsaid_share >= 0.4):
        return result
    result.evidence = _quote(index, first, last, set(claim_tokens), claim.owner)
    # details are checked in the matched window plus one passage on each side
    lo, hi = max(0, first - 1), min(len(index.passages) - 1, last + 1)
    _, context = index.window(lo, hi)
    said_numbers, said_dates = numbers(context), dates(context)
    for value in sorted(claim.numbers):
        if value not in said_numbers and not (value >= 1900 and value <= 2100):
            near = ", ".join(number_name(v) for v in sorted(said_numbers)[:4])
            result.problems.append(
                f"number {number_name(value)} not said here" + (f" (transcript says {near})" if near else "")
            )
    for key in sorted(claim.dates):
        if key not in said_dates:
            near = ", ".join(date_name(d) for d in sorted(said_dates))
            result.problems.append(
                f"date '{date_name(key)}' not said here" + (f" (transcript says {near})" if near else "")
            )
    if result.problems:
        # show the passage that says the other number or date, it is what the reader needs to see
        for k in range(lo, hi + 1):
            said = index.passages[k].text
            if (claim.dates and dates(said) and not claim.dates & dates(said)) or (
                claim.numbers and numbers(said) and not claim.numbers & numbers(said)
            ):
                result.evidence = _quote(index, k, k, set(claim_tokens), claim.owner)
                break
    if claim.owner and index.people and not _owner_present(claim.owner, index, result.evidence.anchor):
        who = result.evidence.speaker
        result.problems.append(f"{claim.owner} not mentioned here" + (f" (said by {who})" if who else ""))
    if result.problems:
        result.verdict = MISMATCH
    elif score >= strict and unsaid_share < 0.35:
        result.verdict = SUPPORTED
    else:
        result.verdict = WEAK
    return result


def missed_commitments(index: Index, claims: list[Claim], limit: int = 10) -> list[Segment]:
    """Things someone promised in the meeting that no claim of the notes covers."""
    covered: list[set[str]] = [set(tokens(c.text)) for c in claims]
    out: list[Segment] = []
    for p in index.passages:
        for sentence in re.split(r"(?<=[.!?])\s+", p.text):
            if not COMMITMENT.search(sentence):
                continue
            toks = set(tokens(sentence))
            if len(toks) < 3:
                continue
            weight = sum(index.weight(t) for t in toks)
            best = max((sum(index.weight(t) for t in toks & c) / weight for c in covered), default=0.0)
            if best < 0.34:
                out.append(Segment(sentence.strip(), p.speaker, p.start))
                break
        if len(out) >= limit:
            break
    return out


def check(claims: list[Claim], segments: list[Segment], strict: float = 0.6, loose: float = 0.35) -> Report:
    index = Index(segments)
    results = [check_claim(c, index, strict=strict, loose=loose) for c in claims]
    return Report(
        results=results,
        missed=missed_commitments(index, claims),
        transcript_words=sum(len(s.text.split()) for s in segments),
        people=index.people,
    )
