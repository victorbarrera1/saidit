# Changelog

All notable changes to this project are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.1.0] - 2026-12-21

### Added

- `saidit check`: verdict for every decision, action item and statement of AI meeting notes (backed, a detail differs, partly backed, not found), with speaker, minute and quote.
- Number, date and owner checks, with what the transcript says instead.
- Warnings for action items without an owner or a due date, and a list of commitments said in the meeting but missing from the notes.
- Transcript readers for WebVTT (Teams, Zoom, YouTube), SRT, JSON and the text exports of Zoom, Otter and Google Meet.
- Reports as colored text, Markdown and JSON, and an exit code for scripts and CI.
- `saidit clean` for a compact transcript to paste into a chatbot, and `saidit prompt` for minutes that are easy to check.
- English and Spanish numbers, dates and stopwords.
