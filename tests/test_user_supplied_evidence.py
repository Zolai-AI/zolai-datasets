from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from scripts import ingest_conversation_sources as ingest
from scripts.user_supplied_evidence.extract import build_evidence_bundle
from scripts.user_supplied_evidence.validate import validate_bundle

WORKSPACE_ROOT = Path(__file__).resolve().parents[2]
CANONICAL_DB = WORKSPACE_ROOT / "data" / "zolai.db"


def test_v2_covers_all_sources_lines_and_nonblank_paragraphs() -> None:
    bundle = build_evidence_bundle(WORKSPACE_ROOT)
    assert validate_bundle(bundle) == []
    assert bundle["summary"]["sources"] == 7
    assert bundle["summary"]["physical_lines"] == 419
    assert len(bundle["line_coverage"]) == 419
    assert bundle["paragraph_coverage"]
    assert all(row["text"].strip() for row in bundle["paragraph_coverage"])
    assert {row["disposition"] for row in bundle["line_coverage"]} <= {
        "extracted", "context", "metadata", "exclusion"
    }


def test_v2_records_have_exact_spans_and_safety_flags() -> None:
    bundle = build_evidence_bundle(WORKSPACE_ROOT)
    sources = {}
    for row in bundle["sources"]:
        sources[row["source_id"]] = Path(row["archive_path"]).read_text().splitlines()
    for record in bundle["records"]:
        link = record["source_link"]
        expected = "\n".join(sources[record["source_id"]][link["line_start"] - 1 : link["line_end"]])
        assert link["text"] == expected
        assert record["review_status"] == "pending_review"
        assert record["license"] == "NEEDS REVIEW"
        assert all(record[field] is False for field in ("verified", "canonical", "gold", "training_ready"))
        assert set(record["confidence"]) == {"extraction", "meaning", "normative", "human_verification"}


def test_v2_preserves_exact_numbers_typos_and_author_marks() -> None:
    records = build_evidence_bundle(WORKSPACE_ROOT)["records"]
    number_values = [row["payload"]["decimal_string"] for row in records if row["category"] == "number_mapping"]
    assert "1,000,000" in number_values
    assert "1,000,000,000,000,000,000" in number_values
    spellings = [row["payload"].get("form") for row in records if row["category"] == "observed_spelling"]
    assert "Cpe" in spellings and "writen" in spellings
    marked = [row for row in records if row["category"] == "author_marked_join_split_variant"]
    assert marked and {row["payload"]["author_marker"] for row in marked} == {"√", "X"}
    assert all(row["payload"]["normative_endorsement"] is False for row in marked)


def test_default_cli_is_v2_and_legacy_stays_exactly_87(tmp_path: Path) -> None:
    # The stable archive lives at the real workspace root; use function checks for output policy.
    outputs, summary = ingest.prepare_evidence_v2_outputs(WORKSPACE_ROOT)
    assert summary["physical_lines"] == 419
    assert any(path.name == "evidence.jsonl" for path in outputs)
    legacy_outputs, legacy_summary = ingest.prepare_outputs(tmp_path)
    assert legacy_summary["claims"] == 87
    claims = next(data for path, data in legacy_outputs.items() if path.name == "claims.jsonl")
    assert len(claims.splitlines()) == 87
    result = subprocess.run(
        [sys.executable, "scripts/ingest_conversation_sources.py", "--workspace-root", str(WORKSPACE_ROOT)],
        cwd=Path(__file__).resolve().parents[1], check=True, capture_output=True, text=True,
    )
    assert json.loads(result.stdout)["methodology"] == "evidence-v2"


def test_v2_idempotency_and_changed_output_refusal(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ingest, "prepare_evidence_v2_outputs", lambda _root: ({tmp_path / "artifact": b"stable\n"}, {"outputs": 1}))
    first = ingest.ingest_evidence_v2(tmp_path, dry_run=False)
    second = ingest.ingest_evidence_v2(tmp_path, dry_run=False)
    assert first["new_files"] == 1 and second["new_files"] == 0
    (tmp_path / "artifact").write_text("changed\n")
    with pytest.raises(ValueError, match="refusing nonidentical overwrite"):
        ingest.ingest_evidence_v2(tmp_path, dry_run=False)


def test_v2_refuses_changed_archived_source_hash(tmp_path: Path) -> None:
    source_archive = WORKSPACE_ROOT / "data/raw/user-supplied/2026-12-30"
    target_archive = tmp_path / "data/raw/user-supplied/2026-12-30"
    shutil.copytree(source_archive, target_archive)
    changed = target_archive / "01-laimalgawm-kammalgawm.txt"
    changed.write_bytes(changed.read_bytes() + b"changed")
    with pytest.raises(ValueError, match="hash mismatch for conversation-01-laimalgawm"):
        build_evidence_bundle(tmp_path)


def test_v2_does_not_touch_canonical_database() -> None:
    before = None if not CANONICAL_DB.exists() else (hashlib.sha256(CANONICAL_DB.read_bytes()).hexdigest(), CANONICAL_DB.stat().st_size, CANONICAL_DB.stat().st_mtime_ns)
    build_evidence_bundle(WORKSPACE_ROOT)
    after = None if not CANONICAL_DB.exists() else (hashlib.sha256(CANONICAL_DB.read_bytes()).hexdigest(), CANONICAL_DB.stat().st_size, CANONICAL_DB.stat().st_mtime_ns)
    assert after == before


def test_package_has_no_database_dependency() -> None:
    package = Path(__file__).resolve().parents[1] / "scripts" / "user_supplied_evidence"
    text = "\n".join(path.read_text() for path in package.glob("*.py"))
    assert "scripts.db" not in text
    assert "sqlite3" not in text
    assert "zolai.db" not in text
