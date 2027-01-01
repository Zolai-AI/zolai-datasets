#!/usr/bin/env python3
"""Build provenance-preserving, internal-only Zolai reading materials."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
import tempfile
from collections import Counter
from collections.abc import Iterable
from pathlib import Path
from typing import Any

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from scripts.db import connect, data_root, row_to_dict, table_columns

SCHEMA_VERSION = "internal-learning-materials/v1"
OUTPUTS = (
    "bible-reading-cards.jsonl", "bible-version-readings.jsonl",
    "bible-chapter-index.jsonl", "general-reading-items.jsonl", "catalog.json",
)
FORBIDDEN = {"alignment", "word_alignment", "ipa", "pronunciation", "definition", "correction", "grammar"}
BIBLE_VERSION_FIELDS = ("english_kjv", "myanmar", "myanmar_judson")


class BuildError(ValueError):
    pass


def resolve_data_path(path: Path) -> Path:
    """Resolve documented ``data/...`` arguments to the shared data root."""
    if path.is_absolute():
        return path
    parts = path.parts
    if parts and parts[0] == "data":
        return data_root().joinpath(*parts[1:])
    return path.resolve()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _require_text(row: dict[str, Any], fields: Iterable[str], locator: str) -> None:
    missing = [field for field in fields if not isinstance(row.get(field), str) or not row[field].strip()]
    if missing:
        raise BuildError(f"{locator}: missing required text/identity/provenance: {', '.join(missing)}")


def load_bible(bible_dir: Path) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], Path]:
    source = bible_dir / "bible-learning-verses.jsonl"
    if not source.is_file():
        raise BuildError(f"missing Bible input: {source}")
    cards: list[dict[str, Any]] = []
    readings: list[dict[str, Any]] = []
    chapters: dict[tuple[str, int], dict[str, Any]] = {}
    seen: set[str] = set()
    with source.open(encoding="utf-8") as stream:
        for line_no, line in enumerate(stream, 1):
            try:
                raw = json.loads(line)
            except json.JSONDecodeError as exc:
                raise BuildError(f"malformed Bible JSONL line {line_no}: {exc.msg}") from exc
            if not isinstance(raw, dict):
                raise BuildError(f"Bible line {line_no}: object required")
            _require_text(raw, ("item_id", "ref", "book", "book_name", "source_table", "source_content_hash", "license_status", "review_status", "text_policy"), f"Bible line {line_no}")
            if raw["item_id"] in seen:
                raise BuildError(f"duplicate Bible item_id: {raw['item_id']}")
            seen.add(raw["item_id"])
            if raw.get("public_release") not in (False, 0):
                raise BuildError(f"Bible line {line_no}: public_release must be 0")
            if not isinstance(raw.get("chapter"), int) or not isinstance(raw.get("verse"), int):
                raise BuildError(f"Bible line {line_no}: integer chapter and verse required")
            versions = raw.get("zolai_versions")
            if not isinstance(versions, dict):
                raise BuildError(f"Bible line {line_no}: zolai_versions object required")
            zolai_versions = {str(k): v for k, v in versions.items() if isinstance(v, str) and v != ""}
            complete_versions = dict(zolai_versions)
            for field in BIBLE_VERSION_FIELDS:
                value = raw.get(field)
                if isinstance(value, str) and value != "":
                    complete_versions[field] = value
            if not complete_versions:
                raise BuildError(f"Bible line {line_no}: no nonempty version text")
            card_id = "card_" + hashlib.sha256(raw["item_id"].encode()).hexdigest()[:24]
            card = {
                "id": card_id, "schema_version": SCHEMA_VERSION, "item_id": raw["item_id"],
                "db_id": raw.get("db_id"), "ref": raw["ref"], "book": raw["book"],
                "book_name": raw["book_name"], "chapter": raw["chapter"], "verse": raw["verse"],
                "versions": dict(sorted(complete_versions.items())), "source_table": raw["source_table"],
                "source_content_hash": raw["source_content_hash"], "usage": raw.get("usage"),
                "license_status": raw["license_status"], "review_status": raw["review_status"],
                "public_release": 0, "text_policy": raw["text_policy"],
                "alignment_status": "verse_level_only",
                "alignment_claim": "No word, phrase, or row-by-row alignment is claimed.",
            }
            cards.append(card)
            key = (raw["book"], raw["chapter"])
            chapter = chapters.setdefault(key, {"book": raw["book"], "book_name": raw["book_name"], "chapter": raw["chapter"], "cards": [], "counts": Counter()})
            chapter["cards"].append((raw["verse"], card_id))
            for edition, text in sorted(zolai_versions.items()):
                reading_id = "reading_" + hashlib.sha256(f"{raw['item_id']}\x1f{edition}".encode()).hexdigest()[:24]
                readings.append({
                    "id": reading_id, "schema_version": SCHEMA_VERSION, "card_id": card_id,
                    "item_id": raw["item_id"], "ref": raw["ref"], "book": raw["book"],
                    "chapter": raw["chapter"], "verse": raw["verse"], "edition": edition,
                    "text": text, "source_table": raw["source_table"],
                    "source_content_hash": raw["source_content_hash"], "license_status": raw["license_status"],
                    "review_status": raw["review_status"], "public_release": 0,
                    "text_policy": raw["text_policy"], "alignment_status": "verse_level_only",
                })
                chapter["counts"][edition] += 1
    cards.sort(key=lambda r: (r["book"], r["chapter"], r["verse"], r["item_id"]))
    readings.sort(key=lambda r: (r["book"], r["chapter"], r["verse"], r["edition"], r["id"]))
    indexes = []
    for key in sorted(chapters):
        value = chapters[key]
        ordered = [card_id for _, card_id in sorted(value["cards"])]
        indexes.append({
            "id": f"chapter:{value['book']}:{value['chapter']}", "schema_version": SCHEMA_VERSION,
            "book": value["book"], "book_name": value["book_name"], "chapter": value["chapter"],
            "card_ids": ordered, "available_editions": sorted(value["counts"]),
            "edition_counts": dict(sorted(value["counts"].items())), "public_release": 0,
            "content_policy": "organizational_index_only_no_generated_content",
        })
    return cards, readings, indexes, source


def load_general(database: Path) -> list[dict[str, Any]]:
    before = sha256_file(database)
    conn = connect(str(database))
    try:
        columns = table_columns(conn, "training_corpus_qwen3_import") or set()
        needed = {"id", "item_id", "text", "source", "source_note", "license_status", "review_status", "public_release", "extra"}
        if not needed <= columns:
            raise BuildError(f"training_corpus_qwen3_import missing columns: {', '.join(sorted(needed - columns))}")
        rows = [row_to_dict(row) for row in conn.execute(
            "SELECT * FROM training_corpus_qwen3_import WHERE source <> ? ORDER BY item_id, id", ("bible",)
        ).fetchall()]
    finally:
        conn.close()
    if sha256_file(database) != before:
        raise BuildError("database changed during SELECT-only build")
    result = []
    seen: set[str] = set()
    for raw in rows:
        locator = f"training_corpus_qwen3_import id={raw.get('id')}"
        _require_text(raw, ("item_id", "text", "source", "source_note", "license_status", "review_status"), locator)
        if raw["item_id"] in seen:
            raise BuildError(f"duplicate general item_id: {raw['item_id']}")
        seen.add(raw["item_id"])
        if raw.get("public_release") not in (False, 0):
            raise BuildError(f"{locator}: public_release must be 0")
        if str(raw["source"]).casefold() == "bible":
            raise BuildError(f"{locator}: Bible source leaked into general reading items")
        extra_raw = raw.get("extra")
        extra: Any = None
        extra_status = "empty"
        if isinstance(extra_raw, str) and extra_raw:
            try:
                extra = json.loads(extra_raw)
                extra_status = "parsed"
            except json.JSONDecodeError:
                extra = {"raw": extra_raw}
                extra_status = "preserved_unparsed"
        elif extra_raw is not None:
            extra = extra_raw
            extra_status = "native"
        item = {key: raw.get(key) for key in sorted(raw) if key != "extra"}
        item.update({
            "schema_version": SCHEMA_VERSION, "extra": extra, "extra_status": extra_status,
            "public_release": 0, "content_policy": "verbatim_source_text_organizational_metadata_only",
        })
        result.append(item)
    return result


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n")
        stream.flush(); os.fsync(stream.fileno())


def _write_json(path: Path, value: dict[str, Any]) -> None:
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(value, stream, ensure_ascii=False, sort_keys=True, indent=2)
        stream.write("\n"); stream.flush(); os.fsync(stream.fileno())


def build(bible_dir: Path, database: Path, target: Path) -> dict[str, Any]:
    cards, readings, chapters, bible_source = load_bible(bible_dir)
    general = load_general(database)
    target.mkdir(parents=True)
    _write_jsonl(target / OUTPUTS[0], cards)
    _write_jsonl(target / OUTPUTS[1], readings)
    _write_jsonl(target / OUTPUTS[2], chapters)
    _write_jsonl(target / OUTPUTS[3], general)
    catalog = {
        "schema_version": SCHEMA_VERSION, "access": "internal_only", "public_release": 0,
        "counts": {"bible_reading_cards": len(cards), "bible_version_readings": len(readings), "bible_chapters": len(chapters), "general_reading_items": len(general)},
        "edition_distribution": dict(sorted(Counter(r["edition"] for r in readings).items())),
        "general_source_distribution": dict(sorted(Counter(str(r["source"]) for r in general).items())),
        "policies": ["preserve_source_strings_verbatim", "verse_level_alignment_only", "no_public_release", "unverified_content_remains_unverified"],
        "review_statement": "Peter waived waiting for a separate external review for this internal build. This is not a claim of exhaustive manual review.",
    }
    _write_json(target / "catalog.json", catalog)
    files = {}
    record_keys = {
        OUTPUTS[0]: "bible_reading_cards", OUTPUTS[1]: "bible_version_readings",
        OUTPUTS[2]: "bible_chapters", OUTPUTS[3]: "general_reading_items",
    }
    for name in OUTPUTS:
        path = target / name
        files[name] = {"sha256": sha256_file(path), "bytes": path.stat().st_size, "records": catalog["counts"].get(record_keys.get(name, ""), 1)}
    manifest = {
        "schema_version": SCHEMA_VERSION, "access": "internal_only", "public_release": 0,
        "inputs": {"bible_learning_verses": {"sha256": sha256_file(bible_source), "bytes": bible_source.stat().st_size}, "database": {"sha256": sha256_file(database), "bytes": database.stat().st_size, "table": "training_corpus_qwen3_import", "query_policy": "SELECT_only_source_not_bible"}},
        "source_fingerprint": hashlib.sha256((sha256_file(bible_source) + sha256_file(database)).encode()).hexdigest(),
        "outputs": files, "counts": catalog["counts"], "policies": catalog["policies"],
        "explicit_exclusions": ["word_alignment", "translation_generation", "ipa", "pronunciation", "definitions", "corrections", "grammar_generation", "public_release"],
    }
    _write_json(target / "manifest.json", manifest)
    return manifest


def validate(output_dir: Path) -> dict[str, Any]:
    manifest_path = output_dir / "manifest.json"
    if not manifest_path.is_file():
        raise BuildError("missing manifest.json")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    observed: dict[str, int] = {}
    for name in OUTPUTS:
        path = output_dir / name
        expected = manifest.get("outputs", {}).get(name, {})
        if not path.is_file() or sha256_file(path) != expected.get("sha256") or path.stat().st_size != expected.get("bytes"):
            raise BuildError(f"hash/size validation failed: {name}")
        if name.endswith(".jsonl"):
            ids: set[str] = set(); count = 0
            with path.open(encoding="utf-8") as stream:
                for line_no, line in enumerate(stream, 1):
                    try: row = json.loads(line)
                    except json.JSONDecodeError as exc: raise BuildError(f"malformed output {name}:{line_no}") from exc
                    if not isinstance(row, dict) or not row.get("id") or row["id"] in ids:
                        raise BuildError(f"schema/duplicate validation failed: {name}:{line_no}")
                    ids.add(row["id"]); count += 1
                    if row.get("public_release") not in (0, False): raise BuildError(f"non-internal row: {name}:{line_no}")
                    if FORBIDDEN.intersection(row): raise BuildError(f"prohibited generated field: {name}:{line_no}")
                    if name != "bible-chapter-index.jsonl" and not row.get("source") and not row.get("source_table"):
                        raise BuildError(f"missing provenance: {name}:{line_no}")
            observed[name] = count
    expected_counts = manifest.get("counts", {})
    mapping = {OUTPUTS[0]: "bible_reading_cards", OUTPUTS[1]: "bible_version_readings", OUTPUTS[2]: "bible_chapters", OUTPUTS[3]: "general_reading_items"}
    for name, key in mapping.items():
        if observed[name] != expected_counts.get(key): raise BuildError(f"count validation failed: {name}")
    return {"status": "VALID", "counts": expected_counts}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--bible-dir", type=Path, required=True)
    parser.add_argument("--database", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true")
    mode.add_argument("--validate-only", action="store_true")
    parser.add_argument("--replace", action="store_true", help="atomically replace a previously valid output directory")
    args = parser.parse_args(argv)
    try:
        args.bible_dir = resolve_data_path(args.bible_dir)
        args.database = resolve_data_path(args.database)
        args.output_dir = resolve_data_path(args.output_dir)
        if args.validate_only:
            print(json.dumps(validate(args.output_dir), sort_keys=True)); return 0
        if args.output_dir.exists() and not args.replace:
            raise BuildError("output directory exists; use --replace for explicit safe replacement")
        if args.output_dir.exists(): validate(args.output_dir)
        staging_parent = args.output_dir.parent
        while not staging_parent.exists() and staging_parent != staging_parent.parent:
            staging_parent = staging_parent.parent
        with tempfile.TemporaryDirectory(prefix=f".{args.output_dir.name}.", dir=staging_parent) as temp:
            staged = Path(temp) / "output"
            manifest = build(args.bible_dir, args.database, staged)
            validate(staged)
            if args.dry_run:
                print(json.dumps({"status": "DRY_RUN", "counts": manifest["counts"]}, sort_keys=True)); return 0
            backup = args.output_dir.with_name(f".{args.output_dir.name}.backup.{os.getpid()}")
            try:
                args.output_dir.parent.mkdir(parents=True, exist_ok=True)
                if args.output_dir.exists(): os.replace(args.output_dir, backup)
                os.replace(staged, args.output_dir)
                if backup.exists(): shutil.rmtree(backup)
            except BaseException:
                if backup.exists() and not args.output_dir.exists(): os.replace(backup, args.output_dir)
                raise
        print(json.dumps({"status": "SUCCEEDED", "output_dir": str(args.output_dir), "counts": manifest["counts"]}, sort_keys=True)); return 0
    except (BuildError, OSError, ValueError) as exc:
        print(json.dumps({"status": "FAILED", "error": str(exc)}), file=sys.stderr); return 2


if __name__ == "__main__":
    raise SystemExit(main())
