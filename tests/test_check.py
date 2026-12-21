from pathlib import Path

from saidit.check import MISMATCH, SUPPORTED, UNSUPPORTED, WEAK, check
from saidit.notes import parse
from saidit.transcript import load, speakers
from saidit.transcript import parse as parse_transcript

EXAMPLE = Path(__file__).resolve().parent.parent / "examples" / "launch-sync"


def run_example():
    segments = load(EXAMPLE / "transcript.vtt")
    claims = parse((EXAMPLE / "notes.md").read_text(), speakers(segments))
    return check(claims, segments)


def verdicts(report):
    return {r.claim.text: r for r in report.results}


def test_example_verdicts():
    results = verdicts(run_example())
    assert results["Launch date stays on March 12."].verdict == SUPPORTED
    assert results["The free trial is extended to 30 days."].verdict == UNSUPPORTED
    budget = results["Ad budget for launch week is $5,000."]
    assert budget.verdict == MISMATCH and "4,000" in budget.problems[0]
    ben = results["Ben: finish the pricing page by Friday"]
    assert ben.verdict == MISMATCH and "Thursday" in ben.problems[0]
    dan = results["Dan to send the press kit to the agency on Monday"]
    assert dan.verdict == MISMATCH and "said by Carla Diaz" in dan.problems[0]


def test_evidence_has_time_and_speaker():
    result = verdicts(run_example())["Launch date stays on March 12."]
    assert result.evidence.speaker == "Ana Rojas"
    assert round(result.evidence.start) == 34
    assert "March 12" in result.evidence.text


def test_action_warnings():
    faq = verdicts(run_example())["Update the FAQ page before launch"]
    assert faq.warnings == ["no owner", "no due date"]


def test_missed_commitment_is_reported():
    missed = run_example().missed
    assert [m.speaker for m in missed] == ["Ben Cole"]
    assert "crash reporting dashboard" in missed[0].text


def test_weak_match_for_partial_overlap():
    segments = parse_transcript("Ana: We talked about the hiring plan and the office move.\n", ".txt")
    claims = parse("- The office move was approved by the board with a new lease", ["Ana"])
    result = check(claims, segments).results[0]
    assert result.verdict in (WEAK, UNSUPPORTED)
    assert result.verdict != SUPPORTED


def test_spoken_numbers_match_written_ones():
    segments = parse_transcript("Dan: The ad budget is four thousand dollars.\n", ".txt")
    claims = parse("- The ad budget is $4,000", ["Dan"])
    assert check(claims, segments).results[0].verdict == SUPPORTED


def test_empty_transcript():
    report = check(parse("- Ship the mobile release on Friday", []), [])
    assert report.results[0].verdict == UNSUPPORTED


def test_claim_with_words_nobody_said_is_not_supported():
    segments = parse_transcript(
        "Ana: The remote needs a power button.\nBen: And the remote should be cheap to build.\n", ".txt"
    )
    result = check(parse("- The remote will be solar powered", ["Ana", "Ben"]), segments).results[0]
    assert result.verdict in (WEAK, UNSUPPORTED)
    assert result.unsaid == ["solar"]


def test_spelled_acronyms_match():
    segments = parse_transcript("Ana: We go with D_V_D_ buttons, not V_C_R_.\n", ".txt")
    claims = parse("- We go with DVD buttons, not VCR", ["Ana"])
    assert check(claims, segments).results[0].verdict == SUPPORTED
