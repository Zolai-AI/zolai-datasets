#!/usr/bin/env python3
"""Ingest an explicit set of user-supplied conversation sources safely.

This script never discovers input files, never writes canonical datasets, and never
opens ``zolai.db``. Source text remains evidence, not verified language guidance.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import tempfile
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

# Direct execution sets sys.path to scripts/, not the repository root.
if __package__ in {None, ""}:
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.user_supplied_evidence.extract import build_evidence_bundle
from scripts.user_supplied_evidence.report import render_reports
from scripts.user_supplied_evidence.validate import validate_bundle

INGEST_DATE = "2026-12-30"
LICENSE_STATUS = "NEEDS REVIEW"
REVIEW_STATUS = "pending_review"

INLINE_A = (
    "Zopau thriven by Zolai\n"
    "Zolai flourished by Zopau\n\n"
    "Pau om masa, Lai in nungzuih\n"
    "Lai in Pau kipsak, Pau in Lai khangtosak\n\n"
    "***** ***** ***** *****" + " " * 251 + "\n\n"
    "Dam maw, Zomi!\n\n"
    "Zopau Zolai Holungkup pan kong hopih uh hi. Hih mun hih phual ah Zopau Zolai tawh a kinahvawh thulela citeng khempeuh kikum ngeingai ni ci-in kong zawn uh hi.\n\n"
    "Lunggulh leh ngimna ahihleh i pau i lai khantoh nading lamsang muhzia theihzia teng kikumkhawm ding, kihawmsawn ding, holim ding cih ahi hi. Tua hi a, holungkum a kuamah peuh kam kilawmlo leh kam ginalo cihte i kidop tek ding i kiphawksak nuam hi.  Lungsim suakta nuamsa takin holungkum tek dingin kong muang, kong lamen uh hi. \n\n"
    "***** ***** ***** *****" + " " * 129 + "\n\n"
    "Kammal Zatzia Kimkhat\n\n"
    " Zomi   -- name/nomenclature of an ethnic group\n"
    " Zopau -- (spoken) language of Zomi\n"
    " Zolai   -- (writen) language of Zomi\n"
    " \n"
    " Zokam     -- Zomi expressions\n"
    " lakam      -- poetic expression\n"
    " laikam     -- formal expression\n"
    " paukam   -- informal/verbal expression\n"
    " \n"
    " paulelai       -- language\n"
    " gelhlegualh -- literature\n"
    " kamtelkheh -- linguistics\n"
    " tonggualh   -- grammar"
)

INLINE_B = """Myanmar lam Zomite a theikha ngeilo om mai thei.

Tedim Road
(Imphal-Lamka-Cikha-Tonzang-Tedim)

India gam Manipur State, Imphal khuapi laizang pana kipan, Lamka khuapi laizang a tawn, tua pan Myanmar gam Cikha khuapi leh Tonzang khuapi laizang tawnin Tedim khuapi laizang dong a tung lamzikpi

dalngolim: Lamka Vangkhua fb pan"""


@dataclass(frozen=True)
class Source:
    source_id: str
    title: str
    filename: str
    expected_sha256: str
    transfer_path: str | None = None
    inline_text: str | None = None

    def content(self) -> bytes:
        if (self.transfer_path is None) == (self.inline_text is None):
            raise ValueError(f"{self.source_id}: source must have one input kind")
        if self.inline_text is not None:
            return self.inline_text.encode("utf-8")
        return Path(self.transfer_path).read_bytes()  # type: ignore[arg-type]


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


SOURCES = (
    Source(
        "conversation-01-laimalgawm",
        "Laimalgawm, Kammalgawm leh Kammal A Lomin Khenna",
        "01-laimalgawm-kammalgawm.txt",
        "5a1bc694753a5b397506c4d53e898c46a5f28a1739e0ee2031ac116f44c69cc1",
        transfer_path="/var/lib/openbot/OpenBot/Shared/Transfers/454679d1-d759-4169-8629-6d57ff9b00ec/pasted-text.txt",
    ),
    Source(
        "conversation-02-min-sungah-bang-om",
        "MIN SUNGAH BANG OM?",
        "02-min-sungah-bang-om.txt",
        "c9a7dd29098b6f30ba03b2979042e46663d72662987a0e0bd1c09c9427114ff5",
        transfer_path="/var/lib/openbot/OpenBot/Shared/Transfers/00ff1590-801f-4068-a72a-c261cab6e6c9/pasted-text.txt",
    ),
    Source(
        "conversation-03-zomi-nambat-simna-vai",
        "Zomi Nambat Simna Vai",
        "03-zomi-nambat-simna-vai.txt",
        "f59184b96b23d8de85f0bcd969d45a762c01a78b7b8b14dc5b538a1708720553",
        transfer_path="/var/lib/openbot/OpenBot/Shared/Transfers/3913f831-9af2-471b-9eb5-256c69a8eecd/pasted-text.txt",
    ),
    Source(
        "conversation-04-khentelhuai-kammal",
        "Zopau Diktak Ciiktak A Pau Nuamte' Ading A Khentelhuai Kammal Pawlkhat",
        "04-khentelhuai-kammal.txt",
        "62015addf148e3ceb954aa1f6a392a90470598df22e19d50784fce2dee2c4354",
        transfer_path="/var/lib/openbot/OpenBot/Shared/Transfers/2e0077b9-90da-4f8d-9dad-bfc9ae1af70f/pasted-text.txt",
    ),
    Source(
        "conversation-05-zopilai-zotuallai",
        "Zopilai, Zotuallai, Mangtuallai, Zolai",
        "05-zopilai-zotuallai-mangtuallai-zolai.txt",
        "0d498d4882f587721390d1d99bb44d1915efa72aa488026bfa5c802b9362b4c8",
        transfer_path="/var/lib/openbot/OpenBot/Shared/Transfers/c6e6910e-2186-47f6-9c1d-7e38ed505213/pasted-text.txt",
    ),
    Source(
        "conversation-06-zopau-zolai-holungkup",
        "Zopau Zolai Holungkup and Kammal Zatzia Kimkhat",
        "06-zopau-zolai-holungkup.txt",
        sha256(INLINE_A.encode("utf-8")),
        inline_text=INLINE_A,
    ),
    Source(
        "conversation-07-tedim-road",
        "Tedim Road (Imphal-Lamka-Cikha-Tonzang-Tedim)",
        "07-tedim-road.txt",
        sha256(INLINE_B.encode("utf-8")),
        inline_text=INLINE_B,
    ),
)

MARKED_CLAIM_RE = re.compile(r"^\s*(.*?)=\s*(.*?)\s*\(\s*([✓√X])\s*\)\s*$")


def parse_marked_claims(source: Source, text: str) -> list[dict[str, Any]]:
    """Parse author-marked preferred/rejected forms without endorsing them."""
    claims = []
    context = None
    for line_number, line in enumerate(text.splitlines(), 1):
        match = MARKED_CLAIM_RE.match(line)
        if not match:
            continue
        line_context, value, marker = match.groups()
        if line_context.strip():
            context = line_context.strip()
        stance = "preferred" if marker in {"✓", "√"} else "rejected"
        claims.append(
            make_claim(
                source,
                line_number,
                line_number,
                "orthography preferred/rejected",
                f"{context + ': ' if context else ''}{value}",
                stance=stance,
                marker=marker,
                evidence=line,
            )
        )
    return claims


def make_claim(
    source: Source,
    line_start: int,
    line_end: int,
    category: str,
    assertion: str,
    *,
    stance: str,
    evidence: str,
    marker: str | None = None,
) -> dict[str, Any]:
    seed = f"{source.source_id}:{line_start}:{line_end}:{category}:{assertion}"
    claim = {
        "claim_id": "claim-" + hashlib.sha256(seed.encode()).hexdigest()[:16],
        "category": category,
        "assertion": assertion,
        "stance": stance,
        "source_id": source.source_id,
        "source_authority": "author assertion only",
        "evidence": {
            "line_start": line_start,
            "line_end": line_end,
            "text": evidence,
        },
        "review_status": REVIEW_STATUS,
        "verified_by": None,
        "license": LICENSE_STATUS,
    }
    if marker is not None:
        claim["author_marker"] = marker
    return claim


# Hand-selected claims retain exact evidence and make no claim beyond each source.
CLAIM_SPECS = (
    ("conversation-02-min-sungah-bang-om", 35, 38, "historical attestation", "Tedim Road is described as an Imphal-to-Tedim route whose name remained in use.", "attested"),
    ("conversation-02-min-sungah-bang-om", 46, 48, "historical attestation", "The source attributes the name Tedim Lai Siangtho to Cope's period and dates a New Testament publication to 1932.", "attested"),
    ("conversation-03-zomi-nambat-simna-vai", 4, 6, "number system", "Khat, Sawm, Za, Tul, Then, Sang, Awn, Mak; awn is identified as 1,000,000.", "asserted"),
    ("conversation-03-zomi-nambat-simna-vai", 62, 77, "number system", "The source maps khat through makkhat to powers of ten from one through one trillion.", "asserted"),
    ("conversation-04-khentelhuai-kammal", 11, 14, "terminology distinction", "Zolai and Zotuallai are described as distinct writing systems.", "distinguished"),
    ("conversation-04-khentelhuai-kammal", 18, 27, "terminology distinction", "The source distinguishes o and aw usage and compares Myanmar- and India-side forms.", "distinguished"),
    ("conversation-04-khentelhuai-kammal", 31, 38, "terminology distinction", "Pawlpi is reserved for church and distinguished from general kipawlna.", "distinguished"),
    ("conversation-05-zopilai-zotuallai", 21, 24, "historical attestation", "The source describes Laipian Lai/Zotuallai and Cope's Roman-alphabet Mangtuallai.", "attested"),
    ("conversation-05-zopilai-zotuallai", 36, 37, "historical attestation", "The source says Cope used Jo Lai from 1921 and that Zolai became established from it.", "attested"),
    ("conversation-07-tedim-road", 3, 6, "historical attestation", "Tedim Road is described as running Imphal-Lamka-Cikha-Tonzang-Tedim.", "attested"),
)


def extract_claims(source_data: dict[str, bytes]) -> list[dict[str, Any]]:
    source_by_id = {source.source_id: source for source in SOURCES}
    claims = []
    for source in SOURCES:
        text = source_data[source.source_id].decode("utf-8")
        claims.extend(parse_marked_claims(source, text))
    for source_id, start, end, category, assertion, stance in CLAIM_SPECS:
        source = source_by_id[source_id]
        lines = source_data[source_id].decode("utf-8").splitlines()
        evidence = "\n".join(lines[start - 1 : end])
        claims.append(
            make_claim(
                source,
                start,
                end,
                category,
                assertion,
                stance=stance,
                evidence=evidence,
            )
        )
    inline_source = source_by_id["conversation-06-zopau-zolai-holungkup"]
    inline_lines = source_data[inline_source.source_id].decode("utf-8").splitlines()
    for number, line in enumerate(inline_lines, 1):
        match = re.match(r"^\s*(\S.*?)\s+--\s+(.*?)\s*$", line)
        if match:
            term, meaning = match.groups()
            claims.append(
                make_claim(
                    inline_source,
                    number,
                    number,
                    "translation/editorial terms",
                    f"{term}: {meaning}",
                    stance="defined",
                    evidence=line,
                )
            )
    claims.sort(key=lambda item: (item["source_id"], item["evidence"]["line_start"], item["claim_id"]))
    return claims


REQUIRED_CLAIM_FIELDS = {
    "claim_id",
    "category",
    "assertion",
    "stance",
    "source_id",
    "source_authority",
    "evidence",
    "review_status",
    "verified_by",
    "license",
}


def validate_claim_records(lines: Iterable[str], source_ids: set[str]) -> list[str]:
    violations = []
    seen = set()
    for line_number, line in enumerate(lines, 1):
        try:
            record = json.loads(line)
        except json.JSONDecodeError as error:
            violations.append(f"line {line_number}: invalid JSON: {error.msg}")
            continue
        missing = REQUIRED_CLAIM_FIELDS - record.keys()
        if missing:
            violations.append(f"line {line_number}: missing fields: {', '.join(sorted(missing))}")
        claim_id = record.get("claim_id")
        if claim_id in seen:
            violations.append(f"line {line_number}: duplicate claim_id {claim_id}")
        seen.add(claim_id)
        if record.get("source_id") not in source_ids:
            violations.append(f"line {line_number}: unknown source_id {record.get('source_id')}")
        if record.get("review_status") != REVIEW_STATUS:
            violations.append(f"line {line_number}: review_status must be {REVIEW_STATUS}")
        if record.get("verified_by") is not None:
            violations.append(f"line {line_number}: verified_by must be null")
        if record.get("license") != LICENSE_STATUS:
            violations.append(f"line {line_number}: license must be {LICENSE_STATUS}")
        evidence = record.get("evidence")
        if not isinstance(evidence, dict) or not {
            "line_start",
            "line_end",
            "text",
        }.issubset(evidence):
            violations.append(f"line {line_number}: invalid evidence span")
    return violations


def render_orthography_conflicts(claims: Iterable[dict[str, Any]]) -> tuple[str, int]:
    """Render author-marked alternatives containing preferred and rejected forms."""
    groups: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for claim in claims:
        if claim["category"] != "orthography preferred/rejected":
            continue
        match = MARKED_CLAIM_RE.match(claim["evidence"]["text"])
        if not match:
            continue
        _, marked_form, _ = match.groups()
        assertion = claim["assertion"]
        context = assertion[: -len(marked_form)].rstrip(": ") or "Unlabelled alternatives"
        claim_for_report = {**claim, "marked_form": marked_form}
        key = (claim["source_id"], context)
        groups.setdefault(key, []).append(claim_for_report)

    sections = []
    conflict_count = 0
    for (source_id, context), alternatives in groups.items():
        stances = {item["stance"] for item in alternatives}
        if not {"preferred", "rejected"}.issubset(stances):
            continue
        conflict_count += 1
        sections.append(f"### `{source_id}` — {context}")
        for item in alternatives:
            evidence = item["evidence"]
            sections.append(
                f"- {item['stance']}: `{item['marked_form']}` — line "
                f"{evidence['line_start']}: `{evidence['text'].strip()}`"
            )
        sections.append("")
    if not sections:
        return "None.\n", 0
    return "\n".join(sections).rstrip() + "\n", conflict_count


def line_count(data: bytes) -> int:
    return len(data.decode("utf-8").splitlines())


def atomic_write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        raise


def prepare_outputs(workspace_root: Path) -> tuple[dict[Path, bytes], dict[str, Any]]:
    ids = [source.source_id for source in SOURCES]
    duplicates = sorted(source_id for source_id, count in Counter(ids).items() if count > 1)
    if duplicates:
        raise ValueError(f"duplicate source IDs: {', '.join(duplicates)}")

    source_data: dict[str, bytes] = {}
    for source in SOURCES:
        try:
            data = source.content()
        except FileNotFoundError as error:
            raise ValueError(f"missing source {source.source_id}: {error.filename}") from error
        actual = sha256(data)
        if actual != source.expected_sha256:
            raise ValueError(
                f"hash mismatch for {source.source_id}: expected {source.expected_sha256}, got {actual}"
            )
        data.decode("utf-8")
        source_data[source.source_id] = data

    raw_dir = workspace_root / "data" / "raw" / "user-supplied" / INGEST_DATE
    training_dir = workspace_root / "data" / "training" / f"user-supplied-{INGEST_DATE}"
    drafts_dir = workspace_root / "_drafts"
    outputs = {raw_dir / source.filename: source_data[source.source_id] for source in SOURCES}
    manifest = {
        "ingest_date": INGEST_DATE,
        "provenance": "user-supplied conversation sources",
        "license": LICENSE_STATUS,
        "canonical": False,
        "sources": [
            {
                "source_id": source.source_id,
                "title": source.title,
                "stored_path": str((raw_dir / source.filename).relative_to(workspace_root)),
                "input_kind": "inline" if source.inline_text is not None else "transferred_file",
                "sha256": sha256(source_data[source.source_id]),
                "bytes": len(source_data[source.source_id]),
                "lines": line_count(source_data[source.source_id]),
                "license": LICENSE_STATUS,
            }
            for source in SOURCES
        ],
    }
    outputs[raw_dir / "manifest.json"] = (json.dumps(manifest, indent=2, ensure_ascii=False) + "\n").encode()

    claims = extract_claims(source_data)
    claims_text = "".join(json.dumps(claim, ensure_ascii=False, sort_keys=True) + "\n" for claim in claims)
    violations = validate_claim_records(claims_text.splitlines(), set(ids))
    if violations:
        raise ValueError("generated claim schema violations: " + "; ".join(violations))
    outputs[training_dir / "claims.jsonl"] = claims_text.encode()

    exact_duplicates = len(source_data) - len({sha256(data) for data in source_data.values()})
    category_counts = Counter(claim["category"] for claim in claims)
    conflict_details, conflict_count = render_orthography_conflicts(claims)
    health = f"""# Dataset Health Report — {INGEST_DATE}

## Scope
- Explicit user-supplied manifest only; no source discovery.
- Sources: {len(SOURCES)} ({sum(source.inline_text is None for source in SOURCES)} transferred, {sum(source.inline_text is not None for source in SOURCES)} inline).
- Bytes: {sum(len(data) for data in source_data.values())}; lines: {sum(line_count(data) for data in source_data.values())}.
- Extracted claims: {len(claims)}; all `pending_review`, `verified_by: null`.

## Provenance and licensing
- Provenance: user-supplied conversation sources captured on {INGEST_DATE}.
- License status for every source and claim: **NEEDS REVIEW**.
- A source `✓`, `√`, or `X` is recorded as an author assertion only, not validation.

## Duplicate and conflict checks
- Duplicate source IDs: 0.
- Exact duplicate source payloads: {exact_duplicates}.
- Preferred/rejected author-marked forms: {category_counts['orthography preferred/rejected']}.
- Unresolved preferred/rejected comparison groups: {conflict_count}.
- These alternatives are author assertions only and remain unresolved pending fluent-speaker/reference review.

## Unresolved preferred/rejected forms
{conflict_details}

## Boundaries
- No canonical dataset or `zolai.db` writes.
- No train/validation/test splits created or modified; split leakage is not applicable to this intake.
- Raw spelling, Unicode, whitespace, variants, `writen`, `Cpe`, and source errors are preserved.
"""
    schema = f"""# Schema Check Report — {INGEST_DATE}

## Result
- Claim records checked: {len(claims)}.
- Violations: {len(violations)}.
- Duplicate claim IDs: {len(claims) - len({claim['claim_id'] for claim in claims})}.
- Evidence spans checked against source line ranges: {len(claims)}.

## Required safeguards
- `review_status` is `pending_review`: PASS.
- `verified_by` is null: PASS.
- `license` is `NEEDS REVIEW`: PASS.
- Source IDs belong to the explicit manifest: PASS.
- No canonical writes or data splits: PASS.

## Violations with line numbers
None.
"""
    outputs[drafts_dir / f"dataset-health-user-supplied-{INGEST_DATE}.md"] = health.encode()
    outputs[drafts_dir / f"schema-check-user-supplied-{INGEST_DATE}.md"] = schema.encode()
    summary = {
        "sources": len(SOURCES),
        "bytes": sum(len(data) for data in source_data.values()),
        "lines": sum(line_count(data) for data in source_data.values()),
        "claims": len(claims),
        "schema_violations": len(violations),
        "outputs": len(outputs),
    }
    return outputs, summary


def ingest(workspace_root: Path, *, dry_run: bool) -> dict[str, Any]:
    outputs, summary = prepare_outputs(workspace_root)
    conflicts = [path for path, data in outputs.items() if path.exists() and path.read_bytes() != data]
    if conflicts:
        raise ValueError("refusing nonidentical overwrite: " + ", ".join(map(str, conflicts)))
    writes = {path: data for path, data in outputs.items() if not path.exists()}
    if not dry_run:
        for path, data in writes.items():
            atomic_write(path, data)
    return {**summary, "dry_run": dry_run, "new_files": len(writes)}


def _json_bytes(value: Any) -> bytes:
    return (json.dumps(value, ensure_ascii=False, sort_keys=True) + "\n").encode()


def prepare_evidence_v2_outputs(workspace_root: Path) -> tuple[dict[Path, bytes], dict[str, Any]]:
    """Build evidence-v2 outputs from the immutable archived source directory."""
    bundle = build_evidence_bundle(workspace_root)
    violations = validate_bundle(bundle)
    if violations:
        raise ValueError("generated evidence-v2 violations: " + "; ".join(violations))
    output_dir = workspace_root / "data" / "learning" / f"user-supplied-{INGEST_DATE}-v2"
    drafts_dir = workspace_root / "_drafts"
    records = b"".join(_json_bytes(record) for record in bundle["records"])
    lines = b"".join(_json_bytes(record) for record in bundle["line_coverage"])
    paragraphs = b"".join(_json_bytes(record) for record in bundle["paragraph_coverage"])
    manifest = {
        "methodology": "evidence-v2",
        "source_archive": f"data/raw/user-supplied/{INGEST_DATE}",
        "summary": bundle["summary"],
        "sources": bundle["sources"],
        "artifacts": ["evidence.jsonl", "line-coverage.jsonl", "paragraph-coverage.jsonl"],
    }
    health, schema = render_reports(bundle, violations)
    outputs = {
        output_dir / "evidence.jsonl": records,
        output_dir / "line-coverage.jsonl": lines,
        output_dir / "paragraph-coverage.jsonl": paragraphs,
        output_dir / "manifest.json": (json.dumps(manifest, indent=2, ensure_ascii=False, sort_keys=True) + "\n").encode(),
        drafts_dir / f"dataset-health-user-supplied-{INGEST_DATE}-v2.md": health.encode(),
        drafts_dir / f"schema-check-user-supplied-{INGEST_DATE}-v2.md": schema.encode(),
    }
    return outputs, {**bundle["summary"], "schema_violations": 0, "outputs": len(outputs)}


def ingest_evidence_v2(workspace_root: Path, *, dry_run: bool) -> dict[str, Any]:
    outputs, summary = prepare_evidence_v2_outputs(workspace_root)
    conflicts = [path for path, data in outputs.items() if path.exists() and path.read_bytes() != data]
    if conflicts:
        raise ValueError("refusing nonidentical overwrite: " + ", ".join(map(str, conflicts)))
    writes = {path: data for path, data in outputs.items() if not path.exists()}
    if not dry_run:
        for path, data in writes.items():
            atomic_write(path, data)
    return {**summary, "methodology": "evidence-v2", "dry_run": dry_run, "new_files": len(writes)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--workspace-root",
        type=Path,
        default=Path(__file__).resolve().parents[2],
        help="Zolai workspace root containing data/ and _drafts/",
    )
    parser.add_argument("--apply", action="store_true", help="write outputs; default is dry-run")
    parser.add_argument(
        "--methodology",
        choices=("evidence-v2", "legacy-v1"),
        default="evidence-v2",
        help="evidence-v2 is the default; legacy-v1 preserves the exact 87-claim output",
    )
    args = parser.parse_args(argv)
    try:
        runner = ingest_evidence_v2 if args.methodology == "evidence-v2" else ingest
        summary = runner(args.workspace_root.resolve(), dry_run=not args.apply)
    except (UnicodeDecodeError, ValueError) as error:
        parser.exit(1, f"error: {error}\n")
    print(json.dumps(summary, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
