# saidit

**Check AI meeting notes against the transcript.** Every decision and action item gets the quote and the minute that backs it, or a flag: a number that was never said, the wrong day, the wrong owner, or something nobody said at all.

[![ci](https://github.com/victorbarrera1/saidit/actions/workflows/ci.yml/badge.svg)](https://github.com/victorbarrera1/saidit/actions/workflows/ci.yml)
![python](https://img.shields.io/badge/python-3.10%2B-blue)
![dependencies](https://img.shields.io/badge/dependencies-none-brightgreen)
![license](https://img.shields.io/badge/license-MIT-green)

![saidit checking AI meeting notes against a Teams transcript](docs/demo.gif)

```bash
pipx install git+https://github.com/victorbarrera1/saidit
```

## Why

Meeting assistants (Teams Copilot, Zoom AI Companion, Gemini in Meet, Otter, or you pasting a transcript into ChatGPT) write minutes that read well and are usually right. "Usually" is the problem: the notes are what people act on, and a summary that says Friday when the person said Thursday, or puts the task on the wrong name, sends the next week in the wrong direction. Checking by hand means scrolling through an hour of transcript for every bullet, so nobody does it.

saidit does that check in under a second, offline, with no API key and no dependencies. It reads the transcript you already have and the notes the AI gave you, and tells you which lines are backed, where, and what differs.

## What it checks

| Verdict | Meaning |
|---|---|
| ✓ backed | The words are in the transcript. You get the speaker, the minute and the quote. |
| ≠ a detail differs | The topic was discussed, but a number, a date or the owner in the notes is not what was said there. |
| ~ partly backed | Some of it was said; read the quote before trusting it. |
| ✗ not found | Nobody said this. saidit lists the words nobody used in the meeting. |

On top of that:

- **Action items without an owner or a due date** are marked, even when they are backed.
- **Commitments missing from the notes**: lines like "I'll set up the dashboard" that no bullet covers are listed at the end.
- **Spoken numbers** match written ones: "four thousand dollars" is `$4,000`, "twenty percent" is `20%`, "tres millones" is 3 million.
- **English and Spanish** meetings and notes, including dates like "el jueves" or "next week".

## Usage

```bash
saidit check transcript.vtt notes.md
```

```
≠ [action item] Ben: finish the pricing page by Friday
    ! date 'Friday' not said here (transcript says Thursday)
    Ben Cole, 01:22: “Yes, I can have the pricing page ready by Thursday.”
✗ [decision] The free trial is extended to 30 days.
    nobody said this in the meeting (never said: free, trial, extended, 30)

Said in the meeting but missing from the notes:
  + Ben Cole, 02:04: “I'll set up the crash reporting dashboard so we can watch the first days.”
```

The notes can be any Markdown or plain text: headings like *Decisions* or *Action items* (or *Acuerdos*, *Tareas*) set the kind of each bullet, and loose paragraphs are split into sentences. Paste them from your clipboard with `-`:

```bash
pbpaste | saidit check meeting.vtt -
```

### Options

| Option | What it does |
|---|---|
| `--format text\|md\|json` | Terminal report (default), a Markdown table to paste back into the doc, or JSON for scripts |
| `--problems-only` | Hide the lines that are fully backed |
| `--fail-on unsupported,mismatch` | Verdicts that make the exit code 1 (add `weak` or `missed`, or use `none`) |
| `--person "Name"` | Add a participant the transcript does not label (repeatable) |
| `--strict 0.6`, `--loose 0.35` | Score needed for ✓, and below which a line is ✗ |

### Two helpers

```bash
saidit clean meeting.vtt > meeting.txt   # compact speaker turns to paste into a chatbot
saidit prompt meeting.vtt | pbcopy       # a prompt that asks for minutes in a shape that is easy to check
```

`clean` merges the turns of each speaker, drops cue numbers and timing lines (about a third fewer characters on a Teams file) and removes the repeated rolling lines of YouTube auto captions.

## Transcript formats

| Source | Format |
|---|---|
| Microsoft Teams | `.vtt` with `<v Speaker>` tags |
| Zoom | cloud recording `.vtt`, or the `[Name] 10:02:15` text export |
| Google Meet | the transcript doc saved as `.txt` |
| Otter | `.txt` export (`Name  0:05` headers) |
| YouTube, Whisper, any captions | `.vtt` or `.srt` |
| Anything else | `Name: text` lines, or JSON segments with `speaker`, `text` and `start` |

## How it works

1. The transcript is split into passages of one speaker (up to about 60 words), each with its start time.
2. The notes are split into claims. Headings and wording decide if a claim is a decision, an action item or a statement, and names of participants become the owner.
3. For every claim saidit looks for the window of one to three passages that covers most of its content words, weighting rare words more (TF-IDF). Words that summaries use but people rarely say ("the team discussed", "agreed") do not count.
4. Numbers, dates and the owner are then checked in that window and the passages around it. A number or a date that differs is reported with what was said instead.
5. Sentences with "I'll", "let me", "voy a", "me encargo" that no claim covers are listed as possibly missing.

Everything is deterministic: the same files give the same report.

## Limits

- saidit checks wording, not meaning. A line that says the opposite of what was said, with the same words ("we will **not** launch"), can still match. Read the quote.
- A good paraphrase can come out as ~ partly backed. That is a prompt to look, not an error.
- It needs a transcript with text. It does not transcribe audio; use your meeting tool or Whisper first.
- Tested on English and Spanish. Other languages work for numbers and quotes but without stopwords or date words.

## Tested with

- The `examples/launch-sync` meeting in this repo (Teams format), which also runs in CI.
- Real meeting transcripts from the [QMSum](https://github.com/Yale-LILY/QMSum) benchmark (AMI product design meetings and Welsh Parliament committees). Sentences from summaries of a *different* meeting came out ✗ 93% of the time, and in an AMI meeting with AI-style notes the three planted errors (a wrong age range, an invented decision and a wrong weekday) were all flagged. The data is not included in this repo.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Wrong verdicts with the transcript lines around them are the most useful bug reports.

## License

[MIT](LICENSE)
