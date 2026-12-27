#!/usr/bin/env python3
"""
Ingest + clean Kaggle master-data v1 into category-separated JSONL.

Reads only (never modifies) /home/ubuntu/zolai-ai/data/kaggle-master-v1/files/*.jsonl
and writes cleaned output to .../kaggle-master-v1/cleaned/.

Stdlib only (no spacy/nltk/cleantext). Streams every file line by line so the
8.8 GiB zolai_corpus_master.jsonl can be processed without loading it into RAM.

Categories detected by schema:
  parallel     -> {en, zolai}                  (bilingual ZO<->EN pairs)
  dictionary   -> {zolai, english[, pos]}      (dictionary entries)
  document     -> {id, source_file, title}     (long document-style text)
  instructions -> {instruction, output}
  orpo         -> {chosen, rejected[, prompt]}
  eval         -> {question, answer}
  monolingual  -> {text}                       (everything else)

Output per category: cleaned/<category>.jsonl  +  cleaned/master_manifest.json
"""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from pathlib import Path

SRC = Path("/home/ubuntu/zolai-ai/data/kaggle-master-v1/files")
OUT = Path("/home/ubuntu/zolai-ai/data/kaggle-master-v1/cleaned")
MANIFEST = OUT / "master_manifest.json"

# Control characters to strip (incl. U+0001 seen at start of final_dataset_hot rows)
CTRL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]")
# Encoding junk left by double-encoded UTF-8 (matches the existing cleaner's ENCODING_JUNK)
ENCODING_JUNK = re.compile(r"[â€™Ã]")
MULTISPACE = re.compile(r"\s+")


def clean_text(text: str) -> str:
    if not text:
        return ""
    text = unicodedata.normalize("NFC", text)
    text = CTRL.sub("", text)
    text = ENCODING_JUNK.sub("", text)
    text = MULTISPACE.sub(" ", text).strip()
    return text


def fp(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def detect_category(rec: dict) -> str:
    keys = set(rec.keys())
    if {"en", "zolai"} <= keys:
        return "parallel"
    if {"zolai", "english"} <= keys and ("pos" in keys or "example_zo" in keys or "example_en" in keys):
        return "dictionary"
    if {"instruction", "output"} <= keys:
        return "instructions"
    if {"chosen", "rejected"} <= keys:
        return "orpo"
    if {"question", "answer"} <= keys:
        return "eval"
    if {"id", "source_file", "title"} <= keys:
        return "document"
    if "text" in keys:
        return "monolingual"
    return "monolingual"


def normalize(rec: dict, cat: str) -> dict | None:
    if cat == "parallel":
        zo = clean_text(rec.get("zolai", "") or rec.get("zo", ""))
        en = clean_text(rec.get("english", "") or rec.get("en", ""))
        if not zo or not en or len(zo) < 3 or len(en) < 3:
            return None
        return {
            "zolai": zo,
            "english": en,
            "source": rec.get("source", ""),
            "dialect": "Tedim",
            "type": "parallel",
        }
    if cat == "dictionary":
        zo = clean_text(rec.get("zolai", ""))
        en = clean_text(rec.get("english", ""))
        if not zo or not en:
            return None
        out = {
            "zolai": zo,
            "english": en,
            "pos": rec.get("pos", ""),
            "dialect": "Tedim",
            "source": rec.get("source", ""),
            "type": "dictionary",
        }
        for k in ("example_zo", "example_en"):
            v = clean_text(rec.get(k, ""))
            if v:
                out[k] = v
        return out
    if cat == "document":
        text = clean_text(rec.get("text", ""))
        if not text or len(text) < 20:
            return None
        return {
            "id": rec.get("id", ""),
            "source_file": rec.get("source_file", ""),
            "title": rec.get("title", ""),
            "text": text,
            "source": rec.get("source", rec.get("source_file", "")),
            "type": "document",
        }
    if cat == "instructions":
        inst = clean_text(rec.get("instruction", ""))
        outp = clean_text(rec.get("output", ""))
        if not inst or not outp:
            return None
        return {
            "instruction": inst,
            "output": outp,
            "source": rec.get("source", ""),
            "category": rec.get("category", ""),
            "type": "instructions",
        }
    if cat == "orpo":
        chosen = clean_text(rec.get("chosen", ""))
        rejected = clean_text(rec.get("rejected", ""))
        prompt = clean_text(rec.get("prompt", ""))
        if not chosen or not rejected or not prompt:
            return None
        return {
            "prompt": prompt,
            "chosen": chosen,
            "rejected": rejected,
            "rule": rec.get("rule", ""),
            "type": "orpo",
        }
    if cat == "eval":
        q = clean_text(rec.get("question", ""))
        a = clean_text(rec.get("answer", ""))
        if not q or not a:
            return None
        return {
            "id": rec.get("id", ""),
            "question": q,
            "answer": a,
            "domain": rec.get("domain", ""),
            "direction": rec.get("direction", ""),
            "type": "eval",
        }
    # monolingual
    text = clean_text(rec.get("text", ""))
    if not text or len(text) < 2:
        return None
    return {
        "text": text,
        "source": rec.get("source", ""),
        "dialect": "Tedim",
        "type": "monolingual",
    }


def process_file(path: Path, seen: set[str], counters: dict) -> list[str]:
    """Stream one JSONL file; return list of output lines (may be huge for big file)."""
    outs: list[str] = []
    n_read = n_out = n_drop_ctrl = n_drop_moji = n_empty = 0
    moji_sample: list[str] = []
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            n_read += 1
            line = line.strip()
            if not line:
                n_empty += 1
                continue
            raw = line
            had_ctrl = "\x00" <= raw[0:1] <= "\x1f" or "\x7f" <= raw[:1] <= "\x9f" or "\x01" in raw
            if had_ctrl:
                n_drop_ctrl += 1
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                counters.setdefault("bad_json", 0)
                counters["bad_json"] += 1
                continue
            cat = detect_category(rec)
            out = normalize(rec, cat)
            if out is None:
                continue
            # fingerprint on normalized text for dedup
            text_key = (
                out.get("text", "")
                or out.get("zolai", "")
                or out.get("instruction", "")
                or out.get("question", "")
            ) + "|" + out.get("english", "") + "|" + out.get("output", "")
            h = fp(text_key)
            if h in seen:
                counters.setdefault("dup", 0)
                counters["dup"] += 1
                continue
            seen.add(h)
            outs.append(json.dumps(out, ensure_ascii=False))
            n_out += 1
            if cat == "monolingual" and ("â€™" in raw or "Ã" in raw):
                n_drop_moji += 1
                if len(moji_sample) < 5:
                    moji_sample.append(raw[:120])
    counters[path.name] = {
        "read": n_read,
        "out": n_out,
        "dropped_ctrl_or_invalid": n_drop_ctrl,
        "possible_mojibake_lines": n_drop_moji,
        "empty_lines": n_empty,
    }
    if moji_sample:
        counters[path.name]["moji_sample"] = moji_sample
    return outs


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    files = sorted(SRC.glob("*.jsonl"))
    if not files:
        print(f"No JSONL files found in {SRC}")
        return

    seen: set[str] = set()
    counters: dict = {}
    per_category: dict[str, list[str]] = {}

    for path in files:
        print(f"Processing {path.name} ...")
        outs = process_file(path, seen, counters)
        # bucket by type for clean separation
        for line in outs:
            rec = json.loads(line)
            t = rec.get("type", "unknown")
            per_category.setdefault(t, []).append(line)

    written: dict[str, int] = {}
    for cat, lines in per_category.items():
        out_path = OUT / f"{cat}.jsonl"
        with open(out_path, "w", encoding="utf-8") as f:
            f.writelines(l + "\n" for l in lines)
        written[cat] = len(lines)
        print(f"  -> {out_path}  {len(lines):,} records")

    total = sum(written.values())
    manifest = {
        "source": str(SRC),
        "output": str(OUT),
        "source_files": [p.name for p in files],
        "records_written": written,
        "total_records": total,
        "unique_fingerprints": len(seen),
        "counters": counters,
        "note": "Raw v1 files untouched; output is cleaned/normalized only.",
    }
    OUT.mkdir(parents=True, exist_ok=True)
    with open(MANIFEST, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    print(f"\nDone. {total:,} total records across {len(written)} categories.")
    print(f"Manifest: {MANIFEST}")


if __name__ == "__main__":
    main()
