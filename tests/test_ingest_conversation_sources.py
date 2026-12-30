from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parents[1] / "scripts" / "ingest_conversation_sources.py"
SPEC = importlib.util.spec_from_file_location("conversation_ingest", SCRIPT)
assert SPEC and SPEC.loader
ingest_module = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = ingest_module
SPEC.loader.exec_module(ingest_module)


def test_byte_copy_hash_manifest_and_unicode_whitespace(tmp_path: Path) -> None:
    summary = ingest_module.ingest(tmp_path, dry_run=False)
    manifest_path = tmp_path / "data/raw/user-supplied/2026-12-30/manifest.json"
    manifest = json.loads(manifest_path.read_text())
    assert summary["sources"] == 7
    for source, entry in zip(ingest_module.SOURCES, manifest["sources"], strict=True):
        output = tmp_path / entry["stored_path"]
        expected = source.content()
        assert output.read_bytes() == expected
        assert hashlib.sha256(output.read_bytes()).hexdigest() == source.expected_sha256
        assert entry["bytes"] == len(expected)
    inline_a = (tmp_path / manifest["sources"][5]["stored_path"]).read_bytes()
    assert b"writen" in inline_a
    assert (" " * 251).encode() in inline_a
    transferred = (tmp_path / manifest["sources"][4]["stored_path"]).read_text()
    assert "Cpe topa" in transferred


def test_missing_source_and_hash_mismatch(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    original = ingest_module.SOURCES
    missing = ingest_module.Source("missing", "Missing", "missing.txt", "0" * 64, transfer_path="/absent")
    monkeypatch.setattr(ingest_module, "SOURCES", (missing,))
    with pytest.raises(ValueError, match="missing source"):
        ingest_module.prepare_outputs(tmp_path)
    bad_hash = ingest_module.Source("bad", "Bad", "bad.txt", "0" * 64, inline_text="text")
    monkeypatch.setattr(ingest_module, "SOURCES", (bad_hash,))
    with pytest.raises(ValueError, match="hash mismatch"):
        ingest_module.prepare_outputs(tmp_path)
    monkeypatch.setattr(ingest_module, "SOURCES", original)


def test_duplicate_ids_rejected(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    source = ingest_module.Source(
        "duplicate", "Duplicate", "one.txt", hashlib.sha256(b"x").hexdigest(), inline_text="x"
    )
    monkeypatch.setattr(ingest_module, "SOURCES", (source, source))
    with pytest.raises(ValueError, match="duplicate source IDs"):
        ingest_module.prepare_outputs(tmp_path)


def test_idempotency_and_nonidentical_overwrite(tmp_path: Path) -> None:
    first = ingest_module.ingest(tmp_path, dry_run=False)
    second = ingest_module.ingest(tmp_path, dry_run=False)
    assert first["new_files"] > 0
    assert second["new_files"] == 0
    raw_file = tmp_path / "data/raw/user-supplied/2026-12-30/01-laimalgawm-kammalgawm.txt"
    raw_file.write_text("changed")
    with pytest.raises(ValueError, match="refusing nonidentical overwrite"):
        ingest_module.ingest(tmp_path, dry_run=False)
    assert raw_file.read_text() == "changed"


def test_dry_run_writes_nothing(tmp_path: Path) -> None:
    summary = ingest_module.ingest(tmp_path, dry_run=True)
    assert summary["dry_run"] is True
    assert summary["new_files"] == summary["outputs"]
    assert list(tmp_path.iterdir()) == []


def test_mark_parsing_supports_check_root_and_x() -> None:
    source = ingest_module.Source(
        "marks", "Marks", "marks.txt", hashlib.sha256(b"x").hexdigest(), inline_text="x"
    )
    claims = ingest_module.parse_marked_claims(
        source, "Thing = alpha (✓)\n= beta (√ )\n= gamma (X)"
    )
    assert [claim["stance"] for claim in claims] == ["preferred", "preferred", "rejected"]
    assert [claim["author_marker"] for claim in claims] == ["✓", "√", "X"]
    assert all(claim["source_authority"] == "author assertion only" for claim in claims)


def test_claims_pending_with_exact_evidence_spans(tmp_path: Path) -> None:
    ingest_module.ingest(tmp_path, dry_run=False)
    claims_path = tmp_path / "data/training/user-supplied-2026-12-30/claims.jsonl"
    claims = [json.loads(line) for line in claims_path.read_text().splitlines()]
    assert claims
    categories = {claim["category"] for claim in claims}
    assert categories == {
        "orthography preferred/rejected",
        "terminology distinction",
        "translation/editorial terms",
        "historical attestation",
        "number system",
    }
    sources = {source.source_id: source.content().decode().splitlines() for source in ingest_module.SOURCES}
    for claim in claims:
        assert claim["review_status"] == "pending_review"
        assert claim["verified_by"] is None
        assert claim["license"] == "NEEDS REVIEW"
        evidence = claim["evidence"]
        expected = "\n".join(
            sources[claim["source_id"]][evidence["line_start"] - 1 : evidence["line_end"]]
        )
        assert evidence["text"] == expected


def test_reports_use_ingestion_specific_paths_and_list_conflicts(tmp_path: Path) -> None:
    drafts = tmp_path / "_drafts"
    drafts.mkdir()
    unrelated_health = drafts / "dataset-health-2026-12-30.md"
    unrelated_schema = drafts / "schema-check-2026-12-30.md"
    unrelated_health.write_text("unrelated health report\n")
    unrelated_schema.write_text("unrelated schema report\n")

    ingest_module.ingest(tmp_path, dry_run=False)

    assert unrelated_health.read_text() == "unrelated health report\n"
    assert unrelated_schema.read_text() == "unrelated schema report\n"
    health = (drafts / "dataset-health-user-supplied-2026-12-30.md").read_text()
    schema = (drafts / "schema-check-user-supplied-2026-12-30.md").read_text()
    assert "Unresolved preferred/rejected comparison groups: 11" in health
    assert "`conversation-01-laimalgawm`" in health
    assert "line 20:" in health
    assert "preferred: `tua ahih manin`" in health
    assert "rejected: `tuaahihmanin`" in health
    assert "Claim records checked: 87" in schema


def test_conflict_renderer_requires_both_stances() -> None:
    source = ingest_module.SOURCES[0]
    claims = ingest_module.parse_marked_claims(source, "Term = good (✓)\n= bad (X)")
    report, count = ingest_module.render_orthography_conflicts(claims)
    assert count == 1
    assert "`good`" in report and "`bad`" in report
    report, count = ingest_module.render_orthography_conflicts(claims[:1])
    assert (report, count) == ("None.\n", 0)


def test_schema_validator_reports_line_numbers() -> None:
    valid = {
        "claim_id": "one",
        "category": "number system",
        "assertion": "one",
        "stance": "asserted",
        "source_id": "source",
        "source_authority": "author assertion only",
        "evidence": {"line_start": 1, "line_end": 1, "text": "one"},
        "review_status": "pending_review",
        "verified_by": None,
        "license": "NEEDS REVIEW",
    }
    lines = [json.dumps(valid), "not json", json.dumps({**valid, "verified_by": "person"})]
    violations = ingest_module.validate_claim_records(lines, {"source"})
    assert any(item.startswith("line 2: invalid JSON") for item in violations)
    assert any(item == "line 3: duplicate claim_id one" for item in violations)
    assert any(item == "line 3: verified_by must be null" for item in violations)


def test_never_mutates_database(tmp_path: Path) -> None:
    database = tmp_path / "data/zolai.db"
    database.parent.mkdir(parents=True)
    database.write_bytes(b"database sentinel")
    before = (database.read_bytes(), database.stat().st_mtime_ns)
    ingest_module.ingest(tmp_path, dry_run=False)
    after = (database.read_bytes(), database.stat().st_mtime_ns)
    assert after == before


def test_legacy_v1_remains_exactly_87_claims(tmp_path: Path) -> None:
    outputs, summary = ingest_module.prepare_outputs(tmp_path)
    claims = next(data for path, data in outputs.items() if path.name == "claims.jsonl")
    assert summary["claims"] == 87
    assert len(claims.splitlines()) == 87
