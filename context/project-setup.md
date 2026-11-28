# Project Setup — zolai-datasets

## Stack
- Python scripts, JSONL/Parquet datasets

## Setup
- `uv sync` or `python -m venv .venv && pip install -r requirements.txt` (see repo docs).

## Development
- Use scripts in `scripts/` for build/validate/mirror workflows.

## Validation
- Run the relevant script with `--help` or repo-documented validation commands.

## Notes
- Read `zolai-datasets/AGENTS.md` before editing.
- Keep secrets in env vars/secret stores; never commit `.env`.
- Use Conventional Commits and verify changes before handoff.
