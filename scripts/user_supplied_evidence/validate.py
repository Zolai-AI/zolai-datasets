"""Strict validation for evidence-v2 bundles."""

from __future__ import annotations

from collections import Counter
from typing import Any

from .model import LICENSE, METHODOLOGY, REVIEW_STATUS
from .source_specs import SOURCES


def validate_bundle(bundle: dict[str, Any]) -> list[str]:
    violations: list[str] = []
    source_lines = {row["source_id"]: row["physical_lines"] for row in bundle.get("sources", [])}
    expected_sources = {spec.source_id for spec in SOURCES}
    if set(source_lines) != expected_sources:
        violations.append("source inventory does not match the seven-source specification")
    if sum(source_lines.values()) != 419:
        violations.append("physical line reconciliation must equal 419")

    ids = []
    for index, record in enumerate(bundle.get("records", []), 1):
        ids.append(record.get("record_id"))
        prefix = f"record {index}"
        if record.get("methodology") != METHODOLOGY:
            violations.append(f"{prefix}: methodology must be {METHODOLOGY}")
        if record.get("source_id") not in source_lines:
            violations.append(f"{prefix}: unknown source")
            continue
        link = record.get("source_link", {})
        if not (isinstance(link.get("line_start"), int) and isinstance(link.get("line_end"), int) and isinstance(link.get("text"), str)):
            violations.append(f"{prefix}: invalid exact source span")
        for field in ("verified", "canonical", "gold", "training_ready"):
            if record.get(field) is not False:
                violations.append(f"{prefix}: {field} must be false")
        if record.get("review_status") != REVIEW_STATUS or record.get("license") != LICENSE:
            violations.append(f"{prefix}: review/license safeguard failed")
        confidence = record.get("confidence", {})
        if set(confidence) != {"extraction", "meaning", "normative", "human_verification"}:
            violations.append(f"{prefix}: confidence dimensions are incomplete")
        if record.get("category") == "number_mapping" and not isinstance(record.get("payload", {}).get("decimal_string"), str):
            violations.append(f"{prefix}: decimal_string must remain a string")
    duplicates = [item for item, count in Counter(ids).items() if count > 1]
    if duplicates:
        violations.append(f"duplicate record IDs: {duplicates}")

    lines = bundle.get("line_coverage", [])
    expected_line_keys = {(source_id, number) for source_id, count in source_lines.items() for number in range(1, count + 1)}
    actual_line_keys = {(row.get("source_id"), row.get("line_start")) for row in lines}
    if len(lines) != 419 or actual_line_keys != expected_line_keys:
        violations.append("line coverage must contain every physical line exactly once")
    if any(row.get("disposition") not in {"extracted", "context", "metadata", "exclusion"} for row in lines):
        violations.append("invalid line disposition")
    if any(not row.get("text", "").strip() for row in bundle.get("paragraph_coverage", [])):
        violations.append("paragraph coverage contains a blank paragraph")
    return violations
