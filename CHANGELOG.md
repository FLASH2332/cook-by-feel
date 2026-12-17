# Changelog

One entry per build step: what was done, what changed, and what is still unverified. Newest last.

## Setup (Dec 17)
- Added the implementation plan in `docs/superpowers/plans/2026-12-17-andaaz.md`, planned around AWS Free plan restrictions.
- Ignored local venv, caches, SAM build output and `demo-media/` (family video and audio never go into git).
- Work happens on branch `build/andaaz`.

## Tooling: uv
- Python dependencies and test runs use uv (`pyproject.toml` + `uv.lock`). Run tests with `uv run pytest`.
- Plan commands updated to match.

## Task 1: Recipe schema and validator
- Added `backend/andaaz/schema.py`: recipe types and `validate()`, which never raises on model output.
- Ranges estimated by a model are discarded; only `exact` (stated) amounts keep their numbers.
- Steps with missing text, bad timestamps or unknown ingredients are flagged.
- 5 tests in `backend/tests/test_schema.py`.

## Task 2: By-eye amounts to ranges
- Added `backend/andaaz/measures.py`: maps phrases like "konjam" or "ek mutthi" to a min/max range by ingredient category.
- "2 katori" uses the family's katori size; with no saved size the amount stays unresolved (this will trigger Ask Paati).
- Amounts confirmed by Paati are never changed.
- 8 tests in `backend/tests/test_measures.py`.
