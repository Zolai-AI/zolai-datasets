"""Regression coverage for canonical database isolation during pytest."""

from __future__ import annotations

import os
import sqlite3
import subprocess
import sys
from pathlib import Path

from tests.conftest import REPO_ROOT, TEST_DB_PATH

CANONICAL_DB = REPO_ROOT.parent / "data" / "zolai.db"


def test_default_db_path_is_a_session_sandbox() -> None:
    """Collection-time imports must resolve away from the shared database."""
    from scripts import db

    assert Path(os.environ["ZOLAI_DB_PATH"]) == TEST_DB_PATH
    assert db.db_path() == TEST_DB_PATH
    assert db.DEFAULT_SQLITE_PATH == TEST_DB_PATH
    assert TEST_DB_PATH != CANONICAL_DB


def test_subprocess_writes_only_to_sandboxed_db() -> None:
    """Script subprocess writes must not fall back to the canonical database."""
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "from scripts.db import connect, db_path; "
                "conn = connect(); "
                "conn.execute('CREATE TABLE isolation_probe (id INTEGER)'); "
                "conn.commit(); conn.close(); print(db_path())"
            ),
        ],
        cwd=REPO_ROOT,
        check=True,
        capture_output=True,
        text=True,
    )

    assert Path(result.stdout.strip()) == TEST_DB_PATH
    assert Path(result.stdout.strip()) != CANONICAL_DB
    with sqlite3.connect(TEST_DB_PATH) as conn:
        assert conn.execute(
            "SELECT name FROM sqlite_master "
            "WHERE type = 'table' AND name = 'isolation_probe'"
        ).fetchone() == ("isolation_probe",)
