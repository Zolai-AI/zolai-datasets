# Sourced word-token pipeline

`scripts/learning/sourced_word_tokens.py` extracts token **occurrences** from explicit, hash-pinned plain-text or JSONL files. It does not crawl, generate language, infer linguistic labels, write databases, update canonical data, or create train/validation splits.

Each manifest source must provide `source_id`, `source_type`, `path_or_uri`, `sha256`, `license_status`, `authority_type`, `synthetic_status`, and `document_id`. JSONL records must contain an exact `sentence`; optional locators, neighbors, and metadata pass through. A hash mismatch, malformed record, missing provenance, unsupported type, or output collision fails the run.

The default is dry-run. Writing requires `--write`, an explicit output directory, and a version:

```sh
python scripts/learning/sourced_word_tokens.py \
  --manifest /path/to/manifest.json --output-dir /path/to/audit-output \
  --version 2026-12-31 --write
```

Outputs are an atomic, versioned JSONL occurrence file and a manifest containing input/output hashes, disposition counts, sanitized arguments, versions, and synthetic-presence status. Synthetic material is audit-only, forced nonauthoritative, and quarantined. Ambiguous punctuation, mixed scripts, malformed combining marks, embedded digits, and configured disputed terminology are also quarantined. Quarantine is not a linguistic judgment or verification result.
