from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from scripts.learning import sourced_word_tokens as subject


def fixture(tmp_path: Path, text: str = "Alpha, beta.\nkhaini stays quarantined.\n") -> Path:
    source = tmp_path / "source.txt"
    source.write_text(text, encoding="utf-8")
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"sources": [{
        "source_id": "structural-1", "source_type": "text", "path_or_uri": source.name,
        "sha256": digest, "license_status": "NEEDS REVIEW", "authority_type": "published-reference",
        "synthetic_status": "none", "document_id": "doc-1",
    }]}), encoding="utf-8")
    return manifest


def test_preserves_surface_sentence_offsets_and_determinism(tmp_path: Path) -> None:
    manifest = fixture(tmp_path)
    first, meta = subject.build(manifest)
    second, _ = subject.build(manifest)
    assert first == second
    alpha = next(item for item in first if item["surface"] == "Alpha")
    assert alpha["sentence"][alpha["char_start"]:alpha["char_end"]] == "Alpha"
    assert alpha["normalized_nfc"] == "Alpha"
    assert meta["record_count"] == len(first)


def test_provenance_hash_is_fail_closed(tmp_path: Path) -> None:
    manifest = fixture(tmp_path)
    payload = json.loads(manifest.read_text())
    payload["sources"][0]["sha256"] = "0" * 64
    manifest.write_text(json.dumps(payload))
    with pytest.raises(subject.InputError, match="sha256 mismatch"):
        subject.build(manifest)


def test_quarantine_and_synthetic_are_nonauthoritative(tmp_path: Path) -> None:
    manifest = fixture(tmp_path, "khaini ab-c a’b singteh here\n")
    payload = json.loads(manifest.read_text())
    payload["sources"][0]["synthetic_status"] = "gemini"
    manifest.write_text(json.dumps(payload))
    rows, meta = subject.build(manifest)
    assert meta["synthetic_present"] is True
    assert all(row["authority_type"] == "nonauthoritative" for row in rows)
    assert all(row["review_status"] == "unreviewed" and row["disposition"] == "quarantine" for row in rows)
    assert any("disputed_terminology" in row["quarantine_reasons"] for row in rows)
    assert any("ambiguous_hyphen" in row["quarantine_reasons"] for row in rows)


def test_approved_doctor_terms_keep_original_surface_without_generic_quarantine(tmp_path: Path) -> None:
    rows, _ = subject.build(
        fixture(tmp_path, "Siavuan siavuanpa SIAVUAN-NU zatui-siavuan other-word\n"),
        casefold_comparison=True,
    )
    by_surface = {row["surface"]: row for row in rows}
    for surface in ("Siavuan", "siavuanpa", "SIAVUAN-NU"):
        assert by_surface[surface]["disposition"] == "candidate"
        assert by_surface[surface]["quarantine_reasons"] == []
        assert by_surface[surface]["comparison_casefold"] == surface.casefold()
        assert by_surface[surface]["sentence"][
            by_surface[surface]["char_start"]:by_surface[surface]["char_end"]
        ] == surface
    assert "disputed_terminology" in by_surface["zatui-siavuan"]["quarantine_reasons"]
    assert "ambiguous_hyphen" in by_surface["other-word"]["quarantine_reasons"]


def test_leaf_quarantine_is_local_to_occurrence_and_accepts_only_local_tawh_sequence(tmp_path: Path) -> None:
    rows, _ = subject.build(
        fixture(
            tmp_path,
            "unrelated singteh tawh remains clear nahteh bare token\n"
            "alpha nahteh tawh omega singteh, tawh final\n",
        )
    )
    leaf_rows = sorted(
        (row for row in rows if row["surface"].casefold() in {"singteh", "nahteh"}),
        key=lambda row: (row["line_start"], row["char_start"]),
    )
    assert [row["quarantine_reasons"] for row in leaf_rows] == [
        [],
        ["disputed_leaf_construction"],
        [],
        ["disputed_leaf_construction"],
    ]
    unrelated = [
        row for row in rows
        if row["surface"] in {"unrelated", "remains", "clear", "bare", "token", "alpha", "omega", "final", "tawh"}
    ]
    assert all("disputed_leaf_construction" not in row["quarantine_reasons"] for row in unrelated)


def test_occurrences_not_deduplicated_and_no_generated_fields(tmp_path: Path) -> None:
    rows, _ = subject.build(fixture(tmp_path, "same same\n"))
    assert [row["surface"] for row in rows] == ["same", "same"]
    assert len({row["id"] for row in rows}) == 2
    forbidden = {"lemma", "meaning", "verified", "compound", "abbreviation_expansion"}
    assert all(not forbidden.intersection(row) for row in rows)


def test_malformed_jsonl_and_missing_provenance_fail(tmp_path: Path) -> None:
    source = tmp_path / "bad.jsonl"; source.write_text("{bad}\n")
    manifest = fixture(tmp_path)
    payload = json.loads(manifest.read_text()); payload["sources"][0]["source_type"] = "jsonl"
    payload["sources"][0]["path_or_uri"] = source.name
    payload["sources"][0]["sha256"] = hashlib.sha256(source.read_bytes()).hexdigest()
    manifest.write_text(json.dumps(payload))
    with pytest.raises(subject.InputError, match="malformed JSONL"):
        subject.build(manifest)
    del payload["sources"][0]["license_status"]; manifest.write_text(json.dumps(payload))
    with pytest.raises(subject.InputError, match="required fields"):
        subject.build(manifest)


def test_dry_run_collision_and_hash_manifest(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    manifest = fixture(tmp_path)
    out = tmp_path / "out"
    assert subject.main(["--manifest", str(manifest), "--output-dir", str(out), "--version", "v1"]) == 0
    assert not out.exists()
    assert json.loads(capsys.readouterr().out)["status"] == "DRY_RUN"
    assert subject.main(["--manifest", str(manifest), "--output-dir", str(out), "--version", "v1", "--write"]) == 0
    output = out / "sourced-word-tokens-v1.jsonl"
    metadata = json.loads((out / "sourced-word-tokens-v1.manifest.json").read_text())
    assert metadata["output_sha256"] == hashlib.sha256(output.read_bytes()).hexdigest()
    assert subject.main(["--manifest", str(manifest), "--output-dir", str(out), "--version", "v1", "--write"]) == 2
    assert not list(out.glob("*.db")) and not list(out.glob("*split*"))
