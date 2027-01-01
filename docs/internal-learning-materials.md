# Internal learning materials

`scripts/learning/build_internal_learning_materials.py` creates a deterministic,
internal-only reading snapshot from the provenance-preserving Bible export and
the non-Bible rows in `training_corpus_qwen3_import`.

```bash
python3.14 scripts/learning/build_internal_learning_materials.py \
  --bible-dir data/bible-learning/2027-01-01 \
  --database data/zolai.db \
  --output-dir data/learning/internal-materials/2027-01-01 --dry-run
```

Omit `--dry-run` to write. Existing output is refused unless `--replace` is
given, and replacement requires the existing snapshot to validate first. Run
`--validate-only` to verify schemas, counts, uniqueness, internal-only status,
provenance, sizes, and hashes.

The builder preserves source text verbatim. It does not infer alignments,
translations, IPA, pronunciation, definitions, corrections, or grammar. Bible
editions are grouped at verse level only. All content remains unverified and
unreleased publicly under its source governance metadata.
