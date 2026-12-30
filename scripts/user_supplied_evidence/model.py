"""Shared constants and deterministic record constructors."""

from __future__ import annotations

import hashlib
from typing import Any

METHODOLOGY = "evidence-v2"
LICENSE = "NEEDS REVIEW"
REVIEW_STATUS = "pending_review"
FALSE_FLAGS = {
    "verified": False,
    "canonical": False,
    "gold": False,
    "training_ready": False,
}
CONFIDENCE = {
    "extraction": "exact_span",
    "meaning": "author_assertion_only",
    "normative": "not_assessed",
    "human_verification": "not_verified",
}


def stable_id(prefix: str, *parts: object) -> str:
    seed = "\x1f".join(str(part) for part in parts)
    return f"{prefix}-" + hashlib.sha256(seed.encode()).hexdigest()[:20]


def evidence_record(
    *,
    source_id: str,
    category: str,
    line_start: int,
    line_end: int,
    text: str,
    payload: dict[str, Any],
    evidence_kind: str = "author_assertion",
) -> dict[str, Any]:
    record_id = stable_id("ev2", source_id, category, line_start, line_end, text, payload)
    return {
        "record_id": record_id,
        "methodology": METHODOLOGY,
        "category": category,
        "payload": payload,
        "source_id": source_id,
        "source_link": {
            "line_start": line_start,
            "line_end": line_end,
            "text": text,
        },
        "evidence_kind": evidence_kind,
        "source_authority": "author assertion only",
        "confidence": dict(CONFIDENCE),
        "review_status": REVIEW_STATUS,
        "license": LICENSE,
        **FALSE_FLAGS,
    }
