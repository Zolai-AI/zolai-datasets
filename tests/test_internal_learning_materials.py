from __future__ import annotations

import json
from pathlib import Path

import pytest

from scripts.db import connect
from scripts.learning import build_internal_learning_materials as subject


def fixtures(tmp_path: Path, *, public_release: int = 0, extra: str = '{"kind":"story"}') -> tuple[Path, Path]:
    bible = tmp_path / "bible"
    bible.mkdir(parents=True)
    rows = [
        {"item_id": "bible:GEN:1:2", "db_id": 2, "ref": "GEN 1:2", "book": "GEN", "book_name": "Genesis", "chapter": 1, "verse": 2, "zolai_versions": {"zo_a": "A’naï, á."}, "english_kjv": "Earth", "myanmar": "မြေကြီး၊", "myanmar_judson": None, "source_table": "bible_verses", "source_content_hash": "hash-2", "usage": "internal", "license_status": "internal", "review_status": "unverified", "public_release": public_release, "text_policy": "verbatim"},
        {"item_id": "bible:GEN:1:1", "db_id": 1, "ref": "GEN 1:1", "book": "GEN", "book_name": "Genesis", "chapter": 1, "verse": 1, "zolai_versions": {"zo_a": "A'na"}, "english_kjv": "Beginning", "myanmar": "အစ၊", "myanmar_judson": "အစဦး၌၊", "source_table": "bible_verses", "source_content_hash": "hash-1", "usage": "internal", "license_status": "internal", "review_status": "unverified", "public_release": 0, "text_policy": "verbatim"},
    ]
    (bible / "bible-learning-verses.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    db = tmp_path / "zolai.db"
    conn = connect(str(db))
    conn.execute("CREATE TABLE training_corpus_qwen3_import (id INTEGER, item_id TEXT, text TEXT, source TEXT, source_note TEXT, license_status TEXT, review_status TEXT, public_release INTEGER, extra TEXT, translation_en TEXT)")
    conn.execute("INSERT INTO training_corpus_qwen3_import VALUES (1,?,?,?,?,?,?,?,?,?)", ("item-1", "Tuni — naïve; မြန်မာ။", "story", "source note", "internal", "unverified", 0, extra, None))
    conn.execute("INSERT INTO training_corpus_qwen3_import VALUES (2,?,?,?,?,?,?,?,?,?)", ("bible-row", "excluded", "bible", "source note", "internal", "unverified", 0, "{}", "invented"))
    conn.commit(); conn.close()
    return bible, db


def jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def test_build_preserves_text_versions_nulls_order_and_excludes_bible(tmp_path: Path) -> None:
    bible, db = fixtures(tmp_path)
    out = tmp_path / "out"
    before = subject.sha256_file(db)
    manifest = subject.build(bible, db, out)
    assert subject.validate(out)["status"] == "VALID"
    assert subject.sha256_file(db) == before
    cards = jsonl(out / "bible-reading-cards.jsonl")
    assert [r["verse"] for r in cards] == [1, 2]
    assert cards[1]["versions"]["zo_a"] == "A’naï, á."
    assert cards[1]["versions"]["myanmar"] == "မြေကြီး၊"
    assert "myanmar_judson" not in cards[1]["versions"]
    readings = jsonl(out / "bible-version-readings.jsonl")
    assert [r["text"] for r in readings] == ["A'na", "A’naï, á."]
    chapter = jsonl(out / "bible-chapter-index.jsonl")[0]
    assert chapter["card_ids"] == [cards[0]["id"], cards[1]["id"]]
    general = jsonl(out / "general-reading-items.jsonl")
    assert [r["item_id"] for r in general] == ["item-1"]
    assert general[0]["text"] == "Tuni — naïve; မြန်မာ။"
    assert general[0]["translation_en"] is None
    assert manifest["counts"] == {"bible_reading_cards": 2, "bible_version_readings": 2, "bible_chapters": 1, "general_reading_items": 1}
    forbidden = subject.FORBIDDEN | {"ipa", "definition", "translation_generated"}
    assert all(not forbidden.intersection(row) for name in subject.OUTPUTS[:4] for row in jsonl(out / name))


def test_extra_valid_and_malformed_are_preserved_safely(tmp_path: Path) -> None:
    _bible, db = fixtures(tmp_path, extra="not-json")
    rows = subject.load_general(db)
    assert rows[0]["extra"] == {"raw": "not-json"}
    assert rows[0]["extra_status"] == "preserved_unparsed"
    _bible2, db2 = fixtures(tmp_path / "other")
    assert subject.load_general(db2)[0]["extra"] == {"kind": "story"}


def test_public_release_rejected_for_bible_and_general(tmp_path: Path) -> None:
    bible, db = fixtures(tmp_path, public_release=1)
    with pytest.raises(subject.BuildError, match="public_release"):
        subject.load_bible(bible)
    bible, db = fixtures(tmp_path / "general")
    conn = connect(str(db)); conn.execute("UPDATE training_corpus_qwen3_import SET public_release=1 WHERE source <> ?", ("bible",)); conn.commit(); conn.close()
    with pytest.raises(subject.BuildError, match="public_release"):
        subject.load_general(db)


def test_determinism_validation_failures_and_atomic_cli(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    bible, db = fixtures(tmp_path)
    a, b = tmp_path / "a", tmp_path / "b"
    subject.build(bible, db, a); subject.build(bible, db, b)
    assert {p.name: p.read_bytes() for p in a.iterdir()} == {p.name: p.read_bytes() for p in b.iterdir()}
    target = tmp_path / "target"
    assert subject.main(["--bible-dir", str(bible), "--database", str(db), "--output-dir", str(target), "--dry-run"]) == 0
    assert not target.exists()
    assert subject.main(["--bible-dir", str(bible), "--database", str(db), "--output-dir", str(target)]) == 0
    assert subject.main(["--bible-dir", str(bible), "--database", str(db), "--output-dir", str(target)]) == 2
    assert subject.main(["--bible-dir", str(bible), "--database", str(db), "--output-dir", str(target), "--validate-only"]) == 0
    original = (target / "manifest.json").read_bytes()
    (target / "general-reading-items.jsonl").write_text("{}\n")
    with pytest.raises(subject.BuildError, match="hash/size"):
        subject.validate(target)
    (target / "manifest.json").write_bytes(original)


@pytest.mark.parametrize("mutation,error", [
    (lambda r: r.update(item_id=""), "missing required"),
    (lambda r: r.update(source_note=""), "missing required"),
])
def test_general_missing_identity_or_provenance_rejected(tmp_path: Path, mutation, error: str) -> None:
    _, db = fixtures(tmp_path)
    conn = connect(str(db)); row = dict(conn.execute("SELECT * FROM training_corpus_qwen3_import WHERE source <> ?", ("bible",)).fetchone()); mutation(row)
    conn.execute("DELETE FROM training_corpus_qwen3_import WHERE source <> ?", ("bible",))
    conn.execute("INSERT INTO training_corpus_qwen3_import VALUES (?,?,?,?,?,?,?,?,?,?)", tuple(row.values())); conn.commit(); conn.close()
    with pytest.raises(subject.BuildError, match=error): subject.load_general(db)
