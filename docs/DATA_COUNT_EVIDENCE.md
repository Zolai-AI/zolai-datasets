# Dataset and dictionary count evidence

This table collects every dataset/dictionary count claim found across the
Zolai docs checked into git, with the exact file path, line, and the file's
last-commit date. It is an evidence table only: it does not pick a winner,
does not add new numbers, and does not change any data.

Rows with the same kind of entity but different numbers are flagged as
conflicts. A "conflict" here means two docs state different figures for the
same thing; it does not mean either is wrong.

| # | Claimed number | What it counts | Source file:line | Date | Conflicts with |
|---|---|---|---|---|---|
| 1 | ~5.1M | deduplicated Zolai sentences (zolai-tedim-v3 training corpus v3) | zolai-datasets/docs/DATASETS.md:10 | 2026-09-04 | #12, #13 |
| 2 | 105k+ | parallel ZO-EN translation pairs (zolai-parallel) | zolai-datasets/docs/DATASETS.md:12 | 2026-09-04 | — |
| 3 | 152k | unified ZO-EN dictionary entries (zolai-dictionary) | zolai-datasets/docs/DATASETS.md:13 | 2026-09-04 | #4, #5 |
| 4 | 103,303 | dictionary table rows, Zolai→English | zolai-core/README.md:199 | 2026-11-24 | #3, #5 |
| 5 | 93,931 | Dictionary (ZO→EN) entries | zolai-datasets/docs/MASTER_PLAN.md:632 | 2026-09-07 | #3, #4 |
| 6 | 113,750 | dictionary_en_zo table rows, English→Zolai | zolai-core/README.md:200 | 2026-11-24 | #7 |
| 7 | 112,220 | Dictionary (EN→ZO) entries | zolai-datasets/docs/MASTER_PLAN.md:633 | 2026-09-07 | #6 |
| 8 | 5,547 | grammar_patterns table rows, sentence patterns | zolai-core/README.md:202 | 2026-11-24 | #9 |
| 9 | 1,188 | Grammar patterns | zolai-datasets/docs/MASTER_PLAN.md:643 | 2026-09-07 | #8 |
| 10 | 50,000+ | canonical_words, verified word entries | zolai-core/README.md:205 | 2026-11-24 | #11, #12, #13 |
| 11 | 23,383 | Vocabulary (generated) | zolai-datasets/docs/MASTER_PLAN.md:640 | 2026-09-07 | #10, #12, #13 |
| 12 | 98,976 | Vocabulary (master, generated) | zolai-datasets/docs/MASTER_PLAN.md:641 | 2026-09-07 | #10, #11, #13 |
| 13 | 533,444 | Vocabulary (online, generated) | zolai-datasets/docs/MASTER_PLAN.md:642 | 2026-09-07 | #10, #11, #12 |
| 14 | 10,000+ | canonical_sentences, verified sentences | zolai-core/README.md:206 | 2026-11-24 | #1, #15 |
| 15 | 3M+ | Corpus (clean) sentences | zolai-datasets/docs/MASTER_PLAN.md:637 | 2026-09-07 | #1, #14 |
| 16 | 62,751 | bible_verses table rows, parallel EN/ZO/MY | zolai-core/README.md:201 | 2026-11-24 | #17 |
| 17 | 31,102 | Bible verses | zolai-datasets/docs/MASTER_PLAN.md:631 | 2026-09-07 | #16 |
| 18 | 27,755 | TongDot English words (download target) | zolai-datasets/docs/MASTER_PLAN.md:147 | 2026-09-07 | #19 |
| 19 | 5,004 | Dictionary (TongDot) entries (built result) | zolai-datasets/docs/MASTER_PLAN.md:636 | 2026-09-07 | #18 |

## Notes
- Dates are the file's last git commit date, unless the document itself states a date.
- No number in this table was newly created; every row quotes a figure already present in a checked-in doc.
- Conflicts are flagged only; no source is preferred and no correction is proposed.
- Datasets themselves are not committed to git (they live on Hugging Face / Kaggle and in the shared `../data` folder), so these counts cannot be recomputed from the repo alone.
