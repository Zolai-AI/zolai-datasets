"""Immutable source inventory and conservative hand-selected evidence spans."""

from __future__ import annotations

from dataclasses import dataclass

INGEST_DATE = "2026-12-30"
ARCHIVE_RELATIVE = "data/raw/user-supplied/2026-12-30"


@dataclass(frozen=True)
class SourceSpec:
    source_id: str
    title: str
    filename: str
    sha256: str
    lines: int


SOURCES = (
    SourceSpec("conversation-01-laimalgawm", "Laimalgawm, Kammalgawm leh Kammal A Lomin Khenna", "01-laimalgawm-kammalgawm.txt", "5a1bc694753a5b397506c4d53e898c46a5f28a1739e0ee2031ac116f44c69cc1", 99),
    SourceSpec("conversation-02-min-sungah-bang-om", "MIN SUNGAH BANG OM?", "02-min-sungah-bang-om.txt", "c9a7dd29098b6f30ba03b2979042e46663d72662987a0e0bd1c09c9427114ff5", 71),
    SourceSpec("conversation-03-zomi-nambat-simna-vai", "Zomi Nambat Simna Vai", "03-zomi-nambat-simna-vai.txt", "f59184b96b23d8de85f0bcd969d45a762c01a78b7b8b14dc5b538a1708720553", 121),
    SourceSpec("conversation-04-khentelhuai-kammal", "Zopau Diktak Ciiktak A Pau Nuamte' Ading A Khentelhuai Kammal Pawlkhat", "04-khentelhuai-kammal.txt", "62015addf148e3ceb954aa1f6a392a90470598df22e19d50784fce2dee2c4354", 42),
    SourceSpec("conversation-05-zopilai-zotuallai", "Zopilai, Zotuallai, Mangtuallai, Zolai", "05-zopilai-zotuallai-mangtuallai-zolai.txt", "0d498d4882f587721390d1d99bb44d1915efa72aa488026bfa5c802b9362b4c8", 47),
    SourceSpec("conversation-06-zopau-zolai-holungkup", "Zopau Zolai Holungkup and Kammal Zatzia Kimkhat", "06-zopau-zolai-holungkup.txt", "478ab8424d155a323f13ee80c7ca815db4d059a8b29084115f0fcf2b1507e62c", 31),
    SourceSpec("conversation-07-tedim-road", "Tedim Road (Imphal-Lamka-Cikha-Tonzang-Tedim)", "07-tedim-road.txt", "292bda126c32411ac118cc85f73c1bcb16cf0c898394e6534bd4f13aea67d472", 8),
)

# Each tuple is source_id, start, end, category, payload. The payload states only
# what the cited span itself states; referenced publications have not been checked.
SPAN_SPECS = (
    ("conversation-01-laimalgawm", 4, 6, "construction_explanation", {"topic": "laimalgawm", "assertion": "The author explains letter combination and ordering."}),
    ("conversation-01-laimalgawm", 10, 12, "construction_explanation", {"topic": "kammalgawm", "assertion": "The author explains combining words into a new expression."}),
    ("conversation-01-laimalgawm", 15, 18, "construction_explanation", {"topic": "kammal a lomin khenna", "assertion": "The author explains splitting long expressions into groups and gives tua ahih manin as an example."}),
    ("conversation-02-min-sungah-bang-om", 9, 13, "phrase", {"form": "Min sungah bang om?", "context": "discussion of the idiom What's in a name?"}),
    ("conversation-02-min-sungah-bang-om", 35, 38, "place_route", {"name": "Tedim Road", "route": ["Imphal", "Lamka", "Behiang", "Cikha", "Tonzang", "Tedim"]}),
    ("conversation-02-min-sungah-bang-om", 46, 58, "historical_citation_claim", {"assertion": "The author gives dates and contributors for works called Tedim Lai Siangtho.", "reference_checked": False}),
    ("conversation-03-zomi-nambat-simna-vai", 4, 6, "number_system", {"terms": ["Khat", "Sawm", "Za", "Tul", "Then", "Sang", "Awn", "Mak"], "assertion": "The author identifies awn with 1,000,000."}),
    ("conversation-03-zomi-nambat-simna-vai", 117, 121, "metadata", {"credit": "Rev. S. T. Hau Go, 1972", "author": "Rev. Pau Lian Mang, D.Theol.", "date_text": "4 Tang 2026 Pithaini"}),
    ("conversation-04-khentelhuai-kammal", 11, 14, "historical_citation_claim", {"assertion": "The author distinguishes Laipian/Zotuallai and Roman-alphabet Mangtuallai/Zolai writing systems.", "reference_checked": False}),
    ("conversation-04-khentelhuai-kammal", 18, 20, "morphology", {"form": "khanglo", "word_form": "khanlawhna", "assertion": "The author presents khanlawhna as a word form of khanglo and discusses o/aw."}),
    ("conversation-04-khentelhuai-kammal", 21, 27, "observed_spelling", {"forms": ["mawhna", "mohna", "to", "tou", "khonkhawng", "khawnkhong"], "standard_spelling_inferred": False}),
    ("conversation-04-khentelhuai-kammal", 31, 38, "construction_explanation", {"topic": "Pawlpi and kipawlna", "assertion": "The author reserves Pawlpi for church and contrasts it with general organizations."}),
    ("conversation-05-zopilai-zotuallai", 19, 24, "historical_citation_claim", {"assertion": "The passage reports traditions and dates concerning Laipian Lai, Zotuallai, and Cope's Roman-alphabet writing.", "reference_checked": False}),
    ("conversation-05-zopilai-zotuallai", 23, 23, "observed_spelling", {"form": "Cpe", "note": "preserved possible typo; no correction inferred", "standard_spelling_inferred": False}),
    ("conversation-05-zopilai-zotuallai", 36, 37, "historical_citation_claim", {"assertion": "The author says Cope used Jo Lai from 1921 and connects it to Zolai.", "reference_checked": False}),
    ("conversation-05-zopilai-zotuallai", 40, 45, "citation_mention", {"assertion": "Three publication references are printed in the source.", "reference_checked": False}),
    ("conversation-06-zopau-zolai-holungkup", 1, 5, "phrase", {"forms": ["Zopau thriven by Zolai", "Zolai flourished by Zopau", "Pau om masa, Lai in nungzuih", "Lai in Pau kipsak, Pau in Lai khangtosak"]}),
    ("conversation-06-zopau-zolai-holungkup", 9, 13, "context", {"topic": "Zopau Zolai Holungkup greeting and purpose"}),
    ("conversation-06-zopau-zolai-holungkup", 21, 21, "observed_spelling", {"form": "writen", "note": "preserved possible typo; no correction inferred", "standard_spelling_inferred": False}),
    ("conversation-07-tedim-road", 3, 6, "place_route", {"name": "Tedim Road", "route": ["Imphal", "Lamka", "Cikha", "Tonzang", "Tedim"]}),
    ("conversation-07-tedim-road", 8, 8, "metadata", {"credit_text": "dalngolim: Lamka Vangkhua fb pan"}),
)
