"""Deterministically extract conservative records and complete coverage ledgers."""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

from .model import LICENSE, METHODOLOGY, evidence_record, stable_id
from .source_specs import ARCHIVE_RELATIVE, SOURCES, SPAN_SPECS

MARK_RE = re.compile(r"^\s*(.*?)=\s*(.*?)\s*\(\s*([✓√X])\s*\)\s*$")
DEFINITION_RE = re.compile(r"^\s*(\S.*?)\s+--\s+(.*?)\s*$")
NUMBER_RE = re.compile(r"^\s*\*{0,2}\s*([a-zA-Z]+)\s*-\s*([0-9][0-9,]*)\s*\(([^)]+)\)")
SEPARATOR_RE = re.compile(r"^[\s.*_\-]+$")


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_archive(workspace_root: Path) -> tuple[dict[str, list[str]], list[dict[str, Any]]]:
    archive = workspace_root / ARCHIVE_RELATIVE
    manifest_path = archive / "manifest.json"
    if not manifest_path.is_file():
        raise ValueError(f"missing archived manifest: {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    by_id = {entry["source_id"]: entry for entry in manifest.get("sources", [])}
    texts: dict[str, list[str]] = {}
    source_rows = []
    for spec in SOURCES:
        entry = by_id.get(spec.source_id)
        if entry is None:
            raise ValueError(f"archived manifest missing source: {spec.source_id}")
        path = archive / spec.filename
        data = path.read_bytes()
        digest = _sha256(data)
        if digest != spec.sha256 or digest != entry.get("sha256"):
            raise ValueError(f"hash mismatch for {spec.source_id}: expected {spec.sha256}, got {digest}")
        lines = data.decode("utf-8").splitlines()
        if len(lines) != spec.lines or len(lines) != entry.get("lines"):
            raise ValueError(f"line-count mismatch for {spec.source_id}")
        texts[spec.source_id] = lines
        source_rows.append({
            "source_id": spec.source_id,
            "title": spec.title,
            "archive_path": str(path),
            "sha256": digest,
            "bytes": len(data),
            "physical_lines": len(lines),
            "license": LICENSE,
            "same_author_independence": "not_established",
        })
    return texts, source_rows


def _span(lines: list[str], start: int, end: int) -> str:
    return "\n".join(lines[start - 1 : end])


def _paragraphs(lines: list[str]) -> list[tuple[int, int, str]]:
    paragraphs = []
    start: int | None = None
    for number in range(1, len(lines) + 2):
        line = lines[number - 1] if number <= len(lines) else ""
        if line.strip() and start is None:
            start = number
        if not line.strip() and start is not None:
            paragraphs.append((start, number - 1, _span(lines, start, number - 1)))
            start = None
    return paragraphs


def _disposition(line: str, extracted_lines: set[int]) -> tuple[str, str]:
    if not line.strip():
        return "exclusion", "blank line"
    if SEPARATOR_RE.fullmatch(line):
        return "exclusion", "visual separator"
    if extracted_lines:
        return "extracted", "supports one or more evidence records"
    if re.search(r"(?:Rev\.|D\.Theol|\b20\d{2}\b|Credit|Creidit|dalngolim)", line):
        return "metadata", "authorship, date, credit, or publication context"
    return "context", "retained as source context; no unsupported linguistic inference"


def build_evidence_bundle(workspace_root: Path) -> dict[str, Any]:
    texts, sources = load_archive(workspace_root)
    records = []
    covered: dict[str, set[int]] = {source_id: set() for source_id in texts}

    for source_id, start, end, category, payload in SPAN_SPECS:
        text = _span(texts[source_id], start, end)
        records.append(evidence_record(source_id=source_id, category=category, line_start=start, line_end=end, text=text, payload=payload))
        covered[source_id].update(range(start, end + 1))

    # Author ✓/√/X lines are assertions, never independent validation.
    for source_id, lines in texts.items():
        context: str | None = None
        for number, line in enumerate(lines, 1):
            match = MARK_RE.match(line)
            if not match:
                continue
            label, form, marker = match.groups()
            context = label.strip() or context
            payload = {
                "context": context,
                "form": form,
                "author_marker": marker,
                "author_stance": "preferred" if marker in {"✓", "√"} else "rejected",
                "normative_endorsement": False,
            }
            records.append(evidence_record(source_id=source_id, category="author_marked_join_split_variant", line_start=number, line_end=number, text=line, payload=payload))
            covered[source_id].add(number)

    # Definitions are extracted only from the source's explicit `term -- meaning` rows.
    definition_source = "conversation-06-zopau-zolai-holungkup"
    for number, line in enumerate(texts[definition_source], 1):
        match = DEFINITION_RE.match(line)
        if match:
            term, meaning = match.groups()
            records.append(evidence_record(source_id=definition_source, category="translation_editorial_term", line_start=number, line_end=number, text=line, payload={"term": term.strip(), "source_definition": meaning.strip(), "pos": None, "morphology": None}))
            covered[definition_source].add(number)

    # Preserve decimal values exactly as printed, including commas.
    number_source = "conversation-03-zomi-nambat-simna-vai"
    for number, line in enumerate(texts[number_source], 1):
        match = NUMBER_RE.match(line)
        if match:
            term, decimal, english = match.groups()
            records.append(evidence_record(source_id=number_source, category="number_mapping", line_start=number, line_end=number, text=line, payload={"term": term, "decimal_string": decimal, "english_text": english}))
            covered[number_source].add(number)

    records.sort(key=lambda row: (row["source_id"], row["source_link"]["line_start"], row["category"], row["record_id"]))

    line_ledger = []
    paragraph_ledger = []
    for source_id, lines in texts.items():
        for number, line in enumerate(lines, 1):
            disposition, reason = _disposition(line, {number} & covered[source_id])
            line_ledger.append({"coverage_id": stable_id("line", source_id, number, line), "source_id": source_id, "line_start": number, "line_end": number, "text": line, "disposition": disposition, "reason": reason})
        for start, end, text in _paragraphs(lines):
            hits = covered[source_id] & set(range(start, end + 1))
            disposition = "extracted" if hits else "metadata" if any(_disposition(lines[n - 1], set())[0] == "metadata" for n in range(start, end + 1)) else "context"
            paragraph_ledger.append({"coverage_id": stable_id("para", source_id, start, end, text), "source_id": source_id, "line_start": start, "line_end": end, "text": text, "disposition": disposition, "reason": "contains extracted evidence" if hits else "retained without linguistic inference"})

    categories = dict(sorted(Counter(row["category"] for row in records).items()))
    dispositions = dict(sorted(Counter(row["disposition"] for row in line_ledger).items()))
    return {
        "methodology": METHODOLOGY,
        "sources": sources,
        "records": records,
        "line_coverage": line_ledger,
        "paragraph_coverage": paragraph_ledger,
        "summary": {
            "sources": len(sources),
            "physical_lines": len(line_ledger),
            "nonblank_paragraphs": len(paragraph_ledger),
            "evidence_records": len(records),
            "category_counts": categories,
            "line_disposition_counts": dispositions,
        },
    }
