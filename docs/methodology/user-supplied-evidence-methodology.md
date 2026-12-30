# User-supplied evidence methodology

`evidence-v2` is the default method for the seven archived sources captured on 2026-12-30. `legacy-v1` remains available and must continue producing exactly 87 claims.

## Inputs and identity

The extractor reads only `/home/ubuntu/zolai-ai/data/raw/user-supplied/2026-12-30`. It checks each of the seven file hashes and line counts against the tracked source specification and archived manifest. It does not use transient OpenBot transfer paths.

IDs, ordering, JSON serialization, and reports are deterministic. Writes use temporary files plus `os.replace`. An existing nonidentical output causes refusal; an identical rerun writes nothing.

## Evidence boundary

Every record links to an exact source line span and retains the exact span text. Extraction is limited to explicit source content: definitions, phrases, join/split variants, author ✓/√/X assertions, observed spellings, explicit morphology, constructions and explanations, translation/editorial terms, number mappings, historical or citation claims, routes, and metadata.

Occurrence does not establish a gloss, part of speech, morphology, or standard spelling. `Cpe` and `writen` are preserved as observed possible typos with no inferred correction. Sources attributed to the same author do not count as independent support. A printed citation is a citation mention, not a checked reference.

Confidence has four independent dimensions: extraction, meaning, normative status, and human verification. All records remain `pending_review` and `NEEDS REVIEW`; `verified`, `canonical`, `gold`, and `training_ready` are false.

## Coverage accounting

`line-coverage.jsonl` assigns `extracted`, `context`, `metadata`, or `exclusion` to every one of the 419 physical lines. `paragraph-coverage.jsonl` assigns a disposition to every nonblank paragraph. Context and exclusion records prevent silent dropping without converting occurrence into linguistic knowledge.

## Isolation

Outputs go to `data/learning/user-supplied-2026-12-30-v2` and `_drafts/*-v2.md`, outside this repository. The package neither imports the database adapter nor imports, opens, or queries `zolai.db`.
