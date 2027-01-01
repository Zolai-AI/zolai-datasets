# Progress Tracker

## 2027-01-01 — Internal learning-material snapshot
- Added a deterministic, SELECT-only builder and validator for internal Bible reading cards, edition readings, chapter indexes, and non-Bible general reading items.
- Source strings and provenance remain verbatim; outputs claim verse-level grouping only and exclude generated alignment, translation, pronunciation, definition, correction, and grammar data.

## 2026-12-31 — Sourced word-token audit pipeline
- Added a dry-run-first, hash-pinned token-occurrence extractor that writes only atomic versioned JSONL audit artifacts and never canonical, dictionary, gold, database, or split data.
- Provenance and exact sentence offsets are retained; synthetic and ambiguous/disputed forms remain nonauthoritative and quarantined for review.

**Last reviewed:** 2026-11-29 (workspace plan refresh; dual-engine refactor complete)

## 2026-09-04 — Setup baseline
- Repo connected to `Zolai-AI/zolai-datasets`;
- Received monorepo `data/` (6.3GB: corpora, dictionaries, models) after distribution.
- Backlog D (HF/Kaggle export) done — 6 export scripts created (config, hf_publisher, kaggle_publisher).

## 2026-11-29 — Dual-engine DB refactor (complete)
- `scripts/db.py`: added `now_iso()` (ISO-8601 UTC), `changes(conn)` (cross-engine affected-row count), `_last_cursor` tracking on `PgConn`; all existing API unchanged.
- `scripts/db_helpers.py` (new): factor layer with `coverage(conn, table, col)` and `portable_upsert(conn, table, cols, vals, conflict_cols)`.
- 50+ scripts refactored to route through `db.py` via `ZOLAI_DB_URL`:
  - Removed all `import sqlite3` / `sqlite3.connect` / `sqlite3.Row` / `sqlite3.*Error` outside `db.py`
  - Removed `conn.row_factory = sqlite3.Row` (redundant)
  - Guarded `PRAGMA …` with `if conn.dialect == "sqlite":`
  - Replaced `SELECT changes()` → `changes(conn)`
  - Replaced `datetime('own')`/`CURRENT_TIMESTAMP` → `now_iso()`
  - Replaced `PRAGMA table_info()` → `table_columns(conn, table)`
  - Type hints `sqlite3.Connection` → `Any`
- Verification: ruff clean on refactored files; `cross_fill_all.py --help` and `fill_all_vocab_gaps.py --help` pass; py_compile OK; no secrets; no personal paths; no `import sqlite3` outside `db.py`.
- Commits: `33c7fcc` (feat: helpers), `b8726f1` (refactor: scripts). Tree clean.

## 2026-11-24 — Stage 1 Option A RBAC/scope alignment (complete, cross-repo)
- `zolai-core`: additive `GET /api/v1/auth/capabilities` (public-safe, never 401, no secrets); RBAC equality guard fixed (rank-aware admin checks); frozen 33 scopes unchanged.
- `zolai-explorer`: capabilities schema/endpoint/hooks; existing `useAuthMe`/`RequireRole` preserved.
- `zolai-web`: Better Auth → core capability mapping adapter (UX/BFF only).
- Workspace docs: `rbac-capabilities.contract.json`, `auth-capabilities.ts`, `rbac-scope-matrix.md` aligned.
- Commits across 4 repos. Verifier VERIFY_PASS.

## Pending
- Fix `test_prediction_api.py` (FastAPI `on_startup` compat) — ZAI-P0-001
- Fix `test_word_attestation` (lazy loading data path) — ZAI-P0-002
- Canonical database schema — ZAI-P1-002

## 2026-12-30 — Conversation-source intake
- Added a provenance-safe, explicit-manifest ingestion script for seven user-supplied sources.
- Intake outputs remain noncanonical, license `NEEDS REVIEW`, and claims remain `pending_review`; the script never writes `zolai.db` or data splits.

## 2026-12-31 — Evidence-led source relearning
- `evidence-v2` is now the default for the archived seven-source intake; `legacy-v1` retains the exact 87 claims.
- Evidence-v2 reconciles all 419 physical lines and every nonblank paragraph to extracted/context/metadata/exclusion dispositions, keeps four confidence dimensions separate, and writes only noncanonical learning artifacts outside the repo.
- Inputs are the hash-checked 2026-12-30 archive; transient transfer paths and `zolai.db` are outside the v2 method.

## 2026-12-30 — Data audit finding preservation
- Repaired report timestamp generation and aligned vocabulary-gap and unattested-phrase DB consumers with their producer schemas; focused scratch-SQLite tests protect report output and pending findings without touching canonical data.

## 2026-12-30 — Pytest database isolation
- `tests/conftest.py` now redirects database resolution to a session-scoped temporary SQLite path before test collection, including subprocesses, so repository tests cannot default to the shared canonical `data/zolai.db`.
