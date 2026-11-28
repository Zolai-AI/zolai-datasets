# zolai-datasets — Zolai bilingual corpora & datasets
![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)
![Version: 0.1.0](https://img.shields.io/badge/Version-0.1.0-blue.svg)

<p align="center"><img src="logo.png" alt="Zolai AI" width="120"></p>

Build scripts and pointers for Zolai datasets. The heavy corpora live on
**HuggingFace Hub / Kaggle** (never in git).

## What's here
- `scripts/` — data pipeline, dictionary, cleaner, bible builders
- `scripts/reconcile_wiki_dictionary.py` — wiki↔dictionary reconciliation audit
- Dataset pointers (HF `peterpausianlian/zolai-*`, Kaggle `zolai-llm-*`)

## Datasets (published, not in git)
| Dataset | Host |
|---|---|
| Parallel ZO⇄EN pairs (105k+) | HuggingFace Hub |
| Dictionary (152k entries) | HuggingFace Hub |
| Training set v3 (~5.1M) | HuggingFace Hub |
| Bible corpus | HuggingFace Hub |
| LoRA adapters (0.5B/3B) | HuggingFace Hub |

## Principles
- Corpora/datasets mirrored, never committed.
- Tokens from `.env` only.
- We credit the **source materials** used to build the Zolai learning system: source
  corpora (Bible translations, TongDot/TongSan dictionaries, web-scraped corpus) are
  processed into our own cleaned, ZVS-2018-aligned database at `data/zolai.db` (SQLite WAL,
  ~2.8GB, 133 user tables, ~3.42M rows as of 2026-11-25). See `data/CREDITS.md` for full attribution. We do NOT
  list third-party dataset repositories as sources.

---

## Part of the Zolai-AI org

This repo is a component of the **Zolai-AI** organization — see the
[org profile](https://github.com/Zolai-AI) for the full ecosystem and
[`.github/CONTRIBUTING.md`](https://github.com/Zolai-AI/.github/blob/main/CONTRIBUTING.md) to contribute.

---

*Zolai AI · preserving Tedim Zolai (ZVS 2018) with a RAG-first bilingual toolkit for the Zomi people.*



---

## Org context

Full project ecosystem, architecture, design, status & plans: **[Zolai AI Project Brain](https://github.com/Zolai-AI/.github/blob/main/docs/ZOLAI_AI_PROJECT_BRAIN.md)**.
Part of the [Zolai-AI](https://github.com/Zolai-AI) org.
