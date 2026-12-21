# Contributing to saidit

Thanks for helping! saidit is small on purpose: Python 3.10+, no runtime dependencies, no API keys, and verdicts you can explain line by line.

## Setup

```bash
git clone https://github.com/victorbarrera1/saidit && cd saidit
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest
ruff check . && ruff format --check .
```

## Branches (git flow)

- `main` holds released versions only, each one tagged (`v0.1.0`, ...).
- `develop` is where the next version comes together.
- Work on `feature/<short-name>` branches created from `develop`, and open your PR against `develop`.
- Releases go through `release/<version>` and are merged into `main` and back into `develop`.
- Urgent fixes for a release go through `hotfix/<version>` from `main`.

## Commits

Small commits, one topic each, in the form `type(scope): description`, for example `fix(transcript): read Otter exports with tabs`. Types: `feat`, `fix`, `docs`, `test`, `refactor`, `chore`.

## What makes a good PR

- A test for every behavior change, with the smallest transcript and notes that show it.
- No runtime dependencies, and nothing that needs a network connection or an API key.
- Keep verdicts deterministic: same files, same output.
- A new transcript format comes with a short sample in `tests/test_transcript.py`.
- Update `CHANGELOG.md` under **Unreleased**.

## Reporting a wrong verdict

Please include the claim, the output of `saidit check TRANSCRIPT NOTES --format json`, what you expected, and the transcript lines around the place where it was said (anonymize names if you need to).
