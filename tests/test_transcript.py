import json

from saidit.transcript import format_time, parse, passages, render, speakers

TEAMS_VTT = """WEBVTT

0f8e/12-0
00:00:03.120 --> 00:00:06.480
<v Ana Rojas>Let's start with the launch date.</v>

0f8e/13-0
00:00:07.000 --> 00:00:09.300
<v Ben Cole>I can have the pricing page ready by Friday.</v>
"""

YOUTUBE_VTT = """WEBVTT
Kind: captions
Language: en

00:00:00.000 --> 00:00:02.000 align:start position:0%
so<00:00:00.500><c> today</c><00:00:01.000><c> we</c>

00:00:02.000 --> 00:00:02.010 align:start position:0%
so today we

00:00:02.010 --> 00:00:04.000 align:start position:0%
so today we
review<00:00:02.500><c> the</c><00:00:03.000><c> budget</c>

00:00:04.000 --> 00:00:04.010 align:start position:0%
review the budget

00:00:04.010 --> 00:00:06.000 align:start position:0%
review the budget
for next quarter
"""

SRT = """1
00:00:01,000 --> 00:00:03,500
Carla: We agreed to move the demo.

2
00:00:04,000 --> 00:00:06,000
Dan: Okay, Tuesday then.
"""

ZOOM = """[Ana Rojas] 10:02:15
Let's start.

[Ben Cole] 10:02:20
Pricing page by Friday.
"""

OTTER = """Ana Rojas  0:05
Let's start with the launch date.

Ben Cole  1:12
I can have the pricing page ready by Friday.
It needs the new screenshots.
"""

MEET = """00:00:05
Ana Rojas: Let's start.
00:01:12
Ben Cole: Pricing page by Friday.
"""

PLAIN = """Ana: Let's start.
Ben: Pricing page by Friday.
It needs screenshots.
"""


def test_teams_vtt_voices_and_times():
    segs = parse(TEAMS_VTT, ".vtt")
    assert [s.speaker for s in segs] == ["Ana Rojas", "Ben Cole"]
    assert segs[1].text == "I can have the pricing page ready by Friday."
    assert segs[1].start == 7.0


def test_youtube_rolling_duplicates_removed():
    segs = parse(YOUTUBE_VTT, ".vtt")
    assert [s.text for s in segs] == ["so today we", "review the budget", "for next quarter"]


def test_srt_with_speaker_prefix():
    segs = parse(SRT, ".srt")
    assert segs[0].speaker == "Carla" and segs[0].text == "We agreed to move the demo."
    assert segs[1].start == 4.0


def test_zoom_text():
    segs = parse(ZOOM, ".txt")
    assert [(s.speaker, s.text) for s in segs] == [
        ("Ana Rojas", "Let's start."),
        ("Ben Cole", "Pricing page by Friday."),
    ]
    assert segs[0].start == 10 * 3600 + 2 * 60 + 15


def test_otter_text_joins_continuation_lines():
    segs = parse(OTTER, ".txt")
    assert segs[1].speaker == "Ben Cole"
    assert segs[1].text.endswith("It needs the new screenshots.")
    assert segs[1].start == 72


def test_meet_timestamp_then_speaker():
    segs = parse(MEET, ".txt")
    assert segs[1].speaker == "Ben Cole" and segs[1].start == 72


def test_plain_speaker_log():
    segs = parse(PLAIN, ".txt")
    assert speakers(segs) == ["Ana", "Ben"]
    assert segs[1].text == "Pricing page by Friday. It needs screenshots."


def test_json_segments_and_qmsum_style():
    data = {
        "meeting_transcripts": [
            {"speaker": "Ana", "content": "Hello  there"},
            {"speaker": "Ben", "content": ""},
        ]
    }
    segs = parse(json.dumps(data), ".json")
    assert len(segs) == 1 and segs[0].text == "Hello there"
    segs = parse(json.dumps([{"speaker": "A", "text": "x", "start": "00:01:00"}]), ".json")
    assert segs[0].start == 60


def test_sentence_is_not_a_speaker():
    segs = parse("Note: this is fine.\nWe said many things: lots of them.\n", ".txt")
    assert segs[0].speaker == "Note"
    assert segs[0].text.endswith("lots of them.")


def test_passages_and_render():
    segs = parse(TEAMS_VTT + "\n00:00:10.000 --> 00:00:11.000\n<v Ben Cole>And the FAQ.</v>\n", ".vtt")
    merged = passages(segs)
    assert len(merged) == 2 and merged[1].text.endswith("And the FAQ.")
    out = render(segs)
    assert out.splitlines()[0] == "[00:03] Ana Rojas: Let's start with the launch date."


def test_format_time():
    assert format_time(None) == "--:--"
    assert format_time(3725) == "1:02:05"
    assert format_time(65.9) == "01:05"
