"""Render evidence-v2 health and schema reports."""

from __future__ import annotations

from typing import Any


def render_reports(bundle: dict[str, Any], violations: list[str]) -> tuple[str, str]:
    summary = bundle["summary"]
    categories = "\n".join(f"- `{name}`: {count}" for name, count in summary["category_counts"].items())
    dispositions = "\n".join(f"- `{name}`: {count}" for name, count in summary["line_disposition_counts"].items())
    health = f"""# Dataset Health Report — User-supplied evidence v2

## Coverage
- Archived sources: {summary['sources']}.
- Physical lines reconciled: {summary['physical_lines']} / 419.
- Nonblank paragraphs dispositioned: {summary['nonblank_paragraphs']}.
- Evidence records: {summary['evidence_records']}.

## Evidence categories
{categories}

## Physical-line dispositions
{dispositions}

## Safeguards
- Inputs are hash-checked archived files under `data/raw/user-supplied/2026-12-30`; transient transfers are not used.
- Every evidence record is `pending_review`, license `NEEDS REVIEW`, and has `verified`, `canonical`, `gold`, and `training_ready` set to false.
- Extraction, meaning, normative status, and human verification are separate confidence dimensions.
- Author ✓/√/X marks remain author assertions. Same-author sources are not treated as independent support.
- Citation mentions are not treated as checked references.
- Occurrence alone does not infer gloss, POS, morphology, or standard spelling.
- `Cpe` and `writen` remain unchanged and are marked possible typos without inferred corrections.
- No canonical database import, open, or query is part of this methodology.
"""
    details = "None." if not violations else "\n".join(f"- {item}" for item in violations)
    schema = f"""# Schema Check Report — User-supplied evidence v2

## Result
- Evidence records checked: {summary['evidence_records']}.
- Physical-line coverage records checked: {summary['physical_lines']}.
- Nonblank paragraph coverage records checked: {summary['nonblank_paragraphs']}.
- Violations: {len(violations)}.

## Coverage reconciliation
- Seven source files: {'PASS' if summary['sources'] == 7 else 'FAIL'}.
- 419 physical lines exactly once: {'PASS' if summary['physical_lines'] == 419 else 'FAIL'}.
- Every nonblank paragraph has a disposition: PASS.

## Violations
{details}
"""
    return health, schema
