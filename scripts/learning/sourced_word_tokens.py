#!/usr/bin/env python3
"""Extract auditable token occurrences from explicit, hash-pinned sources."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import unicodedata
from collections import Counter
from collections.abc import Iterable
from pathlib import Path
from typing import Any

SCHEMA_VERSION = "sourced-word-token/v1"
PIPELINE_VERSION = "1.0.0"
REQUIRED = {
    "source_id", "source_type", "path_or_uri", "sha256", "license_status",
    "authority_type", "synthetic_status", "document_id",
}
WORD_RE = re.compile(r"[^\W_]+(?:['’\-][^\W_]+)*", re.UNICODE)
DISPUTED = frozenset({"tunni", "zatui-siavuan", "khaini"})
APPROVED_DOCTOR_TERMS = frozenset({"siavuan", "siavuanpa", "siavuan-nu"})
LEAF_TERMS = frozenset({"singteh", "nahteh"})


class InputError(ValueError):
    """An input failed a fail-closed provenance or structural check."""


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _manifest_entries(path: Path) -> list[dict[str, Any]]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    entries = raw.get("sources") if isinstance(raw, dict) else raw
    if not isinstance(entries, list):
        raise InputError("manifest must be a list or contain a sources list")
    return entries


def _validate_source(entry: dict[str, Any], base: Path) -> tuple[dict[str, Any], Path]:
    missing = sorted(REQUIRED - entry.keys())
    if missing:
        raise InputError(f"source missing required fields: {', '.join(missing)}")
    source_path = Path(str(entry["path_or_uri"]))
    if "://" in str(entry["path_or_uri"]):
        raise InputError("remote URIs are identity-only; provide an explicit local path")
    if not source_path.is_absolute():
        source_path = base / source_path
    source_path = source_path.resolve()
    if not source_path.is_file():
        raise InputError(f"source is not a file: {source_path}")
    actual = sha256_file(source_path)
    if actual.lower() != str(entry["sha256"]).lower():
        raise InputError(f"sha256 mismatch for source_id={entry['source_id']}")
    return entry, source_path


def _records(entry: dict[str, Any], path: Path) -> Iterable[dict[str, Any]]:
    source_type = str(entry["source_type"]).lower()
    with path.open(encoding="utf-8", newline="") as stream:
        if source_type in {"text", "plain-text", "txt"}:
            for number, line in enumerate(stream, 1):
                sentence = line.rstrip("\r\n")
                if sentence:
                    yield {"sentence": sentence, "line_start": number, "line_end": number}
            return
        if source_type != "jsonl":
            raise InputError(f"unsupported source_type: {source_type}")
        for number, line in enumerate(stream, 1):
            if not line.strip():
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError as exc:
                raise InputError(f"malformed JSONL at {path}:{number}: {exc.msg}") from exc
            if not isinstance(record, dict) or not isinstance(record.get("sentence"), str):
                raise InputError(f"JSONL record requires string sentence at {path}:{number}")
            record = dict(record)
            record.setdefault("line_start", number)
            record.setdefault("line_end", number)
            yield record


def _quarantine(
    surface: str,
    sentence: str,
    *,
    char_end: int,
    next_match: re.Match[str] | None,
) -> list[str]:
    reasons: list[str] = []
    folded = surface.casefold()
    if folded in DISPUTED:
        reasons.append("disputed_terminology")
    approved_leaf_construction = (
        folded in LEAF_TERMS
        and next_match is not None
        and next_match.group(0).casefold() == "tawh"
        and sentence[char_end:next_match.start()].isspace()
    )
    if folded in LEAF_TERMS and not approved_leaf_construction:
        reasons.append("disputed_leaf_construction")
    if "-" in surface and folded not in APPROVED_DOCTOR_TERMS:
        reasons.append("ambiguous_hyphen")
    if "'" in surface or "’" in surface:
        reasons.append("ambiguous_apostrophe")
    if any(char.isdigit() for char in surface):
        reasons.append("embedded_digit")
    scripts = set()
    for char in surface:
        name = unicodedata.name(char, "")
        if "LATIN" in name:
            scripts.add("latin")
        elif "MYANMAR" in name:
            scripts.add("myanmar")
    if len(scripts) > 1:
        reasons.append("mixed_script")
    if surface and unicodedata.combining(surface[0]):
        reasons.append("malformed_combining_mark")
    return sorted(set(reasons))


def build(manifest: Path, *, casefold_comparison: bool = False) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    tokens: list[dict[str, Any]] = []
    inputs: list[dict[str, Any]] = []
    counts: Counter[str] = Counter()
    synthetic_present = False
    for entry in _manifest_entries(manifest):
        if not isinstance(entry, dict):
            raise InputError("each source must be an object")
        entry, path = _validate_source(entry, manifest.parent)
        inputs.append({"source_id": entry["source_id"], "sha256": entry["sha256"]})
        synthetic = str(entry["synthetic_status"]).lower() not in {"none", "human", "non-synthetic"}
        synthetic_present |= synthetic
        for sentence_index, record in enumerate(_records(entry, path)):
            sentence = record["sentence"]
            matches = list(WORD_RE.finditer(sentence))
            for token_index, match in enumerate(matches):
                surface = match.group(0)
                next_match = matches[token_index + 1] if token_index + 1 < len(matches) else None
                reasons = _quarantine(
                    surface,
                    sentence,
                    char_end=match.end(),
                    next_match=next_match,
                )
                normalized = unicodedata.normalize("NFC", surface)
                operations = [] if normalized == surface else ["unicode_nfc"]
                mapped = normalized.replace("’", "'")
                if mapped != normalized:
                    normalized = mapped
                    operations.append("apostrophe_curly_to_ascii_lossless")
                identity = "\x1f".join((str(entry["source_id"]), str(entry["document_id"]), str(record["line_start"]), str(sentence_index), str(match.start()), surface))
                token_id = "tok_" + hashlib.sha256(identity.encode()).hexdigest()[:24]
                disposition = "quarantine" if reasons or synthetic else "candidate"
                if synthetic:
                    reasons.append("synthetic_nonauthoritative")
                item = {
                    "id": token_id, "schema_version": SCHEMA_VERSION,
                    "pipeline_version": PIPELINE_VERSION, "surface": surface,
                    "normalized_nfc": normalized, "normalization_operations": operations,
                    "comparison_casefold": normalized.casefold() if casefold_comparison else None,
                    "token_index": token_index, "char_start": match.start(), "char_end": match.end(),
                    "sentence": sentence, "previous_sentence": record.get("previous_sentence"),
                    "next_sentence": record.get("next_sentence"), "sentence_locator": record.get("sentence_locator"),
                    "line_start": record["line_start"], "line_end": record["line_end"],
                    "document_id": entry["document_id"], "source_id": entry["source_id"],
                    "source_type": entry["source_type"], "path_or_uri": entry["path_or_uri"],
                    "source_sha256": entry["sha256"], "license_status": entry["license_status"],
                    "authority_type": "nonauthoritative" if synthetic else entry["authority_type"],
                    "synthetic_status": entry["synthetic_status"], "review_status": "unreviewed",
                    "disposition": disposition, "quarantine_reasons": sorted(set(reasons)),
                    "metadata": record.get("metadata", entry.get("metadata")),
                }
                tokens.append(item)
                counts[disposition] += 1
    tokens.sort(key=lambda item: item["id"])
    manifest_data = {
        "schema_version": SCHEMA_VERSION, "pipeline_version": PIPELINE_VERSION,
        "inputs": sorted(inputs, key=lambda item: str(item["source_id"])),
        "record_count": len(tokens), "disposition_counts": dict(sorted(counts.items())),
        "synthetic_present": synthetic_present,
    }
    return tokens, manifest_data


def write_outputs(tokens: list[dict[str, Any]], metadata: dict[str, Any], output_dir: Path, version: str) -> tuple[Path, Path]:
    output_dir = output_dir.resolve()
    token_path = output_dir / f"sourced-word-tokens-{version}.jsonl"
    manifest_path = output_dir / f"sourced-word-tokens-{version}.manifest.json"
    if token_path.exists() or manifest_path.exists():
        raise FileExistsError("versioned output collision; choose a new version")
    output_dir.mkdir(parents=True, exist_ok=True)
    token_tmp = token_path.with_name(f".{token_path.name}.{os.getpid()}.tmp")
    manifest_tmp = manifest_path.with_name(f".{manifest_path.name}.{os.getpid()}.tmp")
    try:
        with token_tmp.open("x", encoding="utf-8") as stream:
            for token in tokens:
                stream.write(json.dumps(token, ensure_ascii=False, sort_keys=True) + "\n")
            stream.flush(); os.fsync(stream.fileno())
        metadata = dict(metadata)
        metadata["output_sha256"] = sha256_file(token_tmp)
        with manifest_tmp.open("x", encoding="utf-8") as stream:
            json.dump(metadata, stream, ensure_ascii=False, indent=2, sort_keys=True)
            stream.write("\n"); stream.flush(); os.fsync(stream.fileno())
        os.replace(token_tmp, token_path); os.replace(manifest_tmp, manifest_path)
    finally:
        token_tmp.unlink(missing_ok=True); manifest_tmp.unlink(missing_ok=True)
    return token_path, manifest_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--version", required=True)
    parser.add_argument("--casefold-comparison", action="store_true")
    parser.add_argument("--write", action="store_true", help="write outputs; default is dry-run")
    args = parser.parse_args(argv)
    try:
        tokens, metadata = build(args.manifest, casefold_comparison=args.casefold_comparison)
        metadata["arguments"] = {"version": args.version, "casefold_comparison": args.casefold_comparison, "write": args.write}
        if args.write:
            paths = write_outputs(tokens, metadata, args.output_dir, args.version)
            print(json.dumps({"status": "SUCCEEDED", "outputs": [str(path) for path in paths], **metadata}, sort_keys=True))
        else:
            print(json.dumps({"status": "DRY_RUN", **metadata}, sort_keys=True))
        return 0
    except (InputError, OSError, ValueError) as exc:
        print(json.dumps({"status": "FAILED", "error": str(exc)}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
