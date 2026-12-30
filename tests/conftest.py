#!/usr/bin/env python3
"""Test configuration for zolai-datasets."""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

# Ensure repo root is importable so `scripts.*` imports work.
REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

# The application default is the shared workspace database.  Tests import many
# scripts at collection time and launch subprocesses, so a fixture is too late:
# module-level DB_PATH constants may already point at the canonical database.
# Set a session-scoped scratch target before test modules are imported.  Child
# processes inherit it automatically.
_DB_SANDBOX = tempfile.TemporaryDirectory(prefix="zolai-datasets-pytest-")
TEST_DB_PATH = Path(_DB_SANDBOX.name) / "zolai.db"
_ORIGINAL_DB_PATH = os.environ.get("ZOLAI_DB_PATH")
_ORIGINAL_DB_URL = os.environ.pop("ZOLAI_DB_URL", None)
os.environ["ZOLAI_DB_PATH"] = str(TEST_DB_PATH)


def pytest_unconfigure() -> None:
    """Restore the caller's environment and remove the test DB sandbox."""
    if _ORIGINAL_DB_PATH is None:
        os.environ.pop("ZOLAI_DB_PATH", None)
    else:
        os.environ["ZOLAI_DB_PATH"] = _ORIGINAL_DB_PATH
    if _ORIGINAL_DB_URL is not None:
        os.environ["ZOLAI_DB_URL"] = _ORIGINAL_DB_URL
    _DB_SANDBOX.cleanup()
