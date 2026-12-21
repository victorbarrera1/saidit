import json
from pathlib import Path

from saidit.cli import main

EXAMPLE = Path(__file__).resolve().parent.parent / "examples" / "launch-sync"
VTT = str(EXAMPLE / "transcript.vtt")
NOTES = str(EXAMPLE / "notes.md")


def test_check_text_exit_code(capsys):
    assert main(["check", VTT, NOTES]) == 1
    out = capsys.readouterr().out
    assert "✗ [decision] The free trial is extended to 30 days." in out
    assert "Ben Cole, 01:22: “Yes, I can have the pricing page ready by Thursday.”" in out
    assert "missing from the notes" in out
    assert out.rstrip().endswith("1 not found in the transcript")


def test_check_passes_when_fail_on_none(capsys):
    assert main(["check", VTT, NOTES, "--fail-on", "none"]) == 0


def test_check_json(capsys):
    main(["check", VTT, NOTES, "--format", "json"])
    data = json.loads(capsys.readouterr().out)
    assert data["summary"] == {"supported": 5, "mismatch": 3, "weak": 0, "unsupported": 1}
    assert data["speakers"] == ["Ana Rojas", "Ben Cole", "Carla Diaz", "Dan Park"]
    assert data["missed"][0]["speaker"] == "Ben Cole"


def test_check_markdown(capsys):
    main(["check", VTT, NOTES, "--format", "md"])
    out = capsys.readouterr().out
    assert out.startswith("# saidit report")
    assert (
        "| ✗ | **decision**: The free trial is extended to 30 days. | not found in the transcript "
        "(never said: free, trial, extended, 30) |"
    ) in out


def test_problems_only_hides_supported(capsys):
    main(["check", VTT, NOTES, "--problems-only"])
    assert "Launch date stays on March 12." not in capsys.readouterr().out


def test_notes_from_stdin(capsys, monkeypatch):
    import io

    monkeypatch.setattr("sys.stdin", io.StringIO("- Launch date stays on March 12.\n"))
    assert main(["check", VTT, "-"]) == 0


def test_unknown_fail_on(capsys):
    assert main(["check", VTT, NOTES, "--fail-on", "wrong"]) == 2


def test_missing_file(capsys):
    assert main(["check", "nope.vtt", NOTES]) == 2
    assert "file not found" in capsys.readouterr().err


def test_clean_prints_turns(capsys):
    assert main(["clean", VTT]) == 0
    captured = capsys.readouterr()
    assert captured.out.splitlines()[1].startswith("[00:15] Ben Cole: From the engineering side")
    assert "tokens" in captured.err


def test_prompt_with_transcript(capsys):
    main(["prompt", VTT])
    out = capsys.readouterr().out
    assert "Action items" in out and "[00:03] Ana Rojas:" in out
