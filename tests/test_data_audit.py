"""Focused regression tests for audit report and pending-finding persistence."""

from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

from scripts import data_audit


def _create_scratch_dictionary(path: Path) -> None:
    with sqlite3.connect(path) as conn:
        conn.execute(
            """
            CREATE TABLE dictionary (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                zolai TEXT UNIQUE,
                english TEXT,
                source TEXT,
                entry_version TEXT,
                update_remarks TEXT,
                update_description TEXT,
                zvs_compliance_status TEXT,
                updated_at TEXT
            )
            """
        )


def test_generate_report_writes_json_and_markdown(tmp_path):
    results = [
        {
            "audit": "vocab_gaps",
            "timestamp": "2026-12-30 12:00:00",
            "bible_unique_words": 2,
            "dict_headwords": 1,
            "gaps_count": 1,
            "gaps_high": 1,
            "gaps_medium": 0,
            "gaps_details": [
                {"word": "kha", "bible_freq": 51, "severity": "HIGH"}
            ],
        }
    ]

    json_path, md_path = data_audit.generate_report(results, tmp_path)

    assert json.loads(json_path.read_text(encoding="utf-8")) == results
    markdown = md_path.read_text(encoding="utf-8")
    assert "# Zolai Data Audit Report" in markdown
    assert "| kha | 51 | HIGH |" in markdown


def test_main_persists_vocab_and_phrase_pending_findings(tmp_path, monkeypatch):
    db_path = tmp_path / "audit.db"
    log_dir = tmp_path / "logs"
    _create_scratch_dictionary(db_path)

    vocab_result = {
        "audit": "vocab_gaps",
        "timestamp": "2026-12-30 12:00:00",
        "bible_unique_words": 1,
        "dict_headwords": 0,
        "gaps_count": 1,
        "gaps_high": 0,
        "gaps_medium": 1,
        "gaps_low": 0,
        "gaps_details": [
            {"word": "kha", "bible_freq": 12, "severity": "MEDIUM"}
        ],
    }
    phrase_result = {
        "audit": "phrase_coverage",
        "timestamp": "2026-12-30 12:00:00",
        "total_phrases": 1,
        "checked": 1,
        "zero_attested": 1,
        "low_attested": 0,
        "zero_attested_details": [
            {
                "phrase": "kha tawh",
                "declared_freq": 4,
                "bible_attestation": 0,
                "severity": "HIGH",
            }
        ],
        "low_attested_details": [],
    }

    monkeypatch.setattr(data_audit, "DB_PATH", db_path)
    monkeypatch.setattr(data_audit, "LOG_DIR", log_dir)
    monkeypatch.setattr(data_audit.VocabularyGapAuditor, "run", lambda self: vocab_result)
    monkeypatch.setattr(data_audit.PhraseCoverageAuditor, "run", lambda self: phrase_result)
    monkeypatch.setattr(
        sys,
        "argv",
        ["data_audit.py", "--vocab-gaps", "--phrase-coverage", "--save-db"],
    )

    data_audit.main()

    with sqlite3.connect(db_path) as conn:
        dictionary_row = conn.execute(
            "SELECT zolai, entry_version, update_remarks, "
            "zvs_compliance_status FROM dictionary"
        ).fetchone()
        finding_row = conn.execute(
            "SELECT finding_type, word, source, confidence FROM audit_findings"
        ).fetchone()

    assert dictionary_row == (
        "kha",
        "bible_gap_v1",
        "Bible word not in dictionary, freq=12",
        "pending",
    )
    assert finding_row == (
        "unattested_phrase",
        "kha tawh",
        "phrase_coverage_audit",
        "LOW",
    )
