#!/usr/bin/env python3
"""
Apply gap-filling suggestions (POS, Myanmar, english_clean) from cleansing
staging files into the ``zolai_vocabulary`` table of
/home/ubuntu/zolai-ai/data/zolai.db.

All writes set ``review_status='pending_review'`` — nothing is marked verified
without a human reviewer (Peter's rule). Runs in a transaction with audit-log
entries. Supports a dry-run mode.

Source staging files (in /home/ubuntu/zolai-ai/data/training/dictionary-cleansing-2026-12-19/):
  - cleansing_staging.jsonl   — Tara-scored Myanmar/pos/english per headword

Usage:
    python3 apply_vocabulary_updates.py [--staging-dir DIR] [--db PATH]
                                        [--dry-run] [--limit N]
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_DB = "/home/ubuntu/zolai-ai/data/zolai.db"
DEFAULT_STAGING_DIR = "/home/ubuntu/zolai-ai/data/training/dictionary-cleansing-2026-12-19"


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def load_staging_rows(staging_dir: Path) -> list[dict]:
    """Load and de-duplicate cleansing_staging.jsonl rows."""
    fpath = staging_dir / "cleansing_staging.jsonl"
    rows: list[dict] = []
    seen: set[str] = set()
    if not fpath.exists():
        print(f"  (skip missing) {fpath}", file=sys.stderr)
        return rows
    with open(fpath, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            headword = (row.get("headword") or row.get("zolai") or "").strip()
            if headword in seen:
                continue
            seen.add(headword)
            row["_source_file"] = fpath.name
            rows.append(row)
    return rows


def build_update(row: dict) -> dict | None:
    """Convert a cleansing_staging row into a zolai_vocabulary column update."""
    headword = (row.get("headword") or row.get("zolai") or "").strip()
    if not headword:
        return None

    myanmar = row.get("myanmar")
    pos = row.get("pos")
    english = row.get("english")
    confidence = row.get("confidence")
    source = row.get("source", "cleansing_staging")
    source_file = row.get("_source_file", "")

    updates: dict[str, object] = {}
    remark_parts: list[str] = []

    if pos:
        updates["pos"] = pos.strip()
        remark_parts.append(f"pos={pos!r}")
    if myanmar:
        updates["myanmar"] = myanmar.strip()
        remark_parts.append("myanmar=<set>")
    # english_clean: use the staging 'english' field if present
    if english:
        updates["english_clean"] = english.strip()
        remark_parts.append(f"english_clean={english!r}")

    updates["review_status"] = "pending_review"
    updates["pos_evidence"] = "cleansing_staging"
    updates["confidence"] = confidence if confidence is not None else 0.5
    updates["update_remarks"] = "; ".join(remark_parts) if remark_parts else "staging import"
    updates["update_description"] = f"Imported from {source_file} via apply_vocabulary_updates.py"
    updates["version"] = 1

    if not any(k in updates for k in ("pos", "myanmar", "english_clean")):
        return None

    return {"zolai": headword, "updates": updates}


def apply_rows(
    conn: sqlite3.Connection,
    rows: list[dict],
    dry_run: bool = False,
    limit: int | None = None,
) -> dict[str, int]:
    """Apply staging updates to the zolai_vocabulary table. Returns counts."""
    stats = {"matched": 0, "unmatched": 0, "skipped_nothing": 0, "applied": 0}

    cur = conn.cursor()
    processed = 0
    for row in rows:
        if limit is not None and processed >= limit:
            break
        prepared = build_update(row)
        if not prepared:
            stats["skipped_nothing"] += 1
            continue
        processed += 1

        headword = prepared["zolai"]
        updates = prepared["updates"]

        # Find the row by headword (case-insensitive, exact match first).
        cur.execute(
            "SELECT id, pos, myanmar, english_clean, review_status FROM zolai_vocabulary "
            "WHERE lower(zolai) = lower(?) LIMIT 1",
            (headword,),
        )
        found = cur.fetchone()
        if not found:
            stats["unmatched"] += 1
            print(f"  UNMATCHED: {headword}", file=sys.stderr)
            continue

        row_id = found[0]
        stats["matched"] += 1

        current_pos, current_my, current_ec, current_review = found[1], found[2], found[3], found[4]
        write_cols: dict[str, object] = {}
        if "pos" in updates and updates["pos"] != current_pos:
            write_cols["pos"] = updates["pos"]
        if "myanmar" in updates and updates["myanmar"] != current_my:
            write_cols["myanmar"] = updates["myanmar"]
        if "english_clean" in updates and updates["english_clean"] != current_ec:
            write_cols["english_clean"] = updates["english_clean"]
        write_cols["review_status"] = "pending_review"
        write_cols["pos_evidence"] = updates.get("pos_evidence", "cleansing_staging")
        write_cols["confidence"] = updates.get("confidence")
        write_cols["updated_at"] = now_iso()

        for k in ("pos", "myanmar", "english_clean"):
            if k in write_cols:
                cur_val = {"pos": current_pos, "myanmar": current_my, "english_clean": current_ec}[k]
                if write_cols[k] == cur_val:
                    del write_cols[k]

        if not any(k in write_cols for k in ("pos", "myanmar", "english_clean", "confidence")):
            stats["skipped_nothing"] += 1
            continue

        stats["applied"] += 1
        if dry_run:
            print(f"  [dry-run] id={row_id} {headword}: {write_cols}")
            continue

        set_clause = ", ".join(f"{k} = ?" for k in write_cols)
        params = list(write_cols.values()) + [row_id]
        cur.execute(
            f"UPDATE zolai_vocabulary SET {set_clause} WHERE id = ?",
            params,
        )
        cur.execute(
            "INSERT INTO data_audit_log "
            "(table_name, row_id, field, old_value, new_value, changed_at, reason) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                "zolai_vocabulary",
                row_id,
                "gap_fill_staging_import",
                json.dumps({"pos": current_pos, "myanmar": current_my, "english_clean": current_ec}, ensure_ascii=False),
                json.dumps({k: v for k, v in write_cols.items() if k in ("pos", "myanmar", "english_clean", "confidence")}, ensure_ascii=False),
                now_iso(),
                f"apply_vocabulary_updates.py source={source_file}",
            ),
        )

    if not dry_run:
        conn.commit()
    return stats


def main() -> int:
    ap = argparse.ArgumentParser(description="Apply gap-filling updates to the zolai_vocabulary table")
    ap.add_argument("--staging-dir", default=DEFAULT_STAGING_DIR,
                    help="Directory containing cleansing_staging.jsonl")
    ap.add_argument("--db", default=DEFAULT_DB,
                    help="Path to zolai.db (read-write)")
    ap.add_argument("--limit", type=int, default=None,
                    help="Max entries to apply (for testing)")
    ap.add_argument("--dry-run", action="store_true",
                    help="Report what would be written without modifying the DB")
    args = ap.parse_args()

    staging_dir = Path(args.staging_dir)
    print(f"Staging dir: {staging_dir}")
    print(f"DB:          {args.db}")
    print(f"Dry run:     {args.dry_run}")
    print()

    rows = load_staging_rows(staging_dir)
    print(f"Loaded {len(rows)} staging rows")

    conn = sqlite3.connect(args.db)
    try:
        stats = apply_rows(conn, rows, dry_run=args.dry_run, limit=args.limit)
    finally:
        conn.close()

    print()
    print("Results:")
    print(f"  matched        : {stats['matched']}")
    print(f"  unmatched      : {stats['unmatched']}")
    print(f"  skipped (none) : {stats['skipped_nothing']}")
    print(f"  applied        : {stats['applied']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
