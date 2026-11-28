"""Small, typed helpers for dual-engine database scripts.

Provides portable replacements for ad-hoc SQL that scripts used to inline
against ``sqlite3`` directly:

* ``coverage(conn, table, col)`` — ``(total, filled)`` for a column, using
  parameterized ``?`` placeholders (translated to ``%s`` on postgres).
* ``portable_upsert(conn, table, cols, vals, conflict_cols)`` —
  ``INSERT … ON CONFLICT (…) DO UPDATE SET …`` using ``?`` placeholders; the
  connection's ``translate`` rewrites them for the active engine.

Both work on sqlite (default) and PostgreSQL (``ZOLAI_DB_URL``).
"""

from __future__ import annotations

from typing import Any, Iterable

from db import connect, db_path  # noqa: E402  (scripts add scripts/ to sys.path)


def coverage(conn: Any, table: str, col: str) -> tuple[int, int]:
    """Return ``(total, filled)`` for ``table.col``.

    ``filled`` counts non-null, non-empty values. Placeholders are parameterized
    so the same call runs on sqlite and postgres.
    """
    total = conn.execute(
        f"SELECT COUNT(*) FROM {table}"
    ).fetchone()[0]
    filled = conn.execute(
        f"SELECT COUNT(*) FROM {table} WHERE {col} IS NOT NULL AND {col} != ?",
        ("",),
    ).fetchone()[0]
    return int(total or 0), int(filled or 0)


def portable_upsert(
    conn: Any,
    table: str,
    cols: Iterable[str],
    vals: Iterable[Any],
    conflict_cols: Iterable[str],
) -> Any:
    """Insert ``vals`` into ``table.cols``, updating on conflict.

    Uses ``?`` placeholders; ``conn.translate`` converts them to ``%s`` on
    postgres. Returns the cursor so callers can read ``rowcount``/``lastrowid``.
    """
    cols_list = list(cols)
    vals_list = list(vals)
    conflict_list = list(conflict_cols)

    col_sql = ", ".join(cols_list)
    placeholders = ", ".join(["?"] * len(cols_list))
    conflict_sql = ", ".join(conflict_list)
    update_sql = ", ".join(f"{c} = excluded.{c}" for c in cols_list
                           if c not in conflict_list)

    sql = (
        f"INSERT INTO {table} ({col_sql}) VALUES ({placeholders}) "
        f"ON CONFLICT ({conflict_sql}) DO UPDATE SET {update_sql}"
    )
    return conn.execute(sql, tuple(vals_list))
