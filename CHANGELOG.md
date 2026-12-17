# Changelog

One entry per build step: what was done, what changed, and what is still unverified. Newest last.

## Setup (Dec 17)
- Added the implementation plan in `docs/superpowers/plans/2026-12-17-andaaz.md`, planned around AWS Free plan restrictions.
- Ignored local venv, caches, SAM build output and `demo-media/` (family video and audio never go into git).
- Work happens on branch `build/andaaz`.

## Tooling: uv
- Python dependencies and test runs use uv (`pyproject.toml` + `uv.lock`). Run tests with `uv run pytest`.
- Plan commands updated to match.
