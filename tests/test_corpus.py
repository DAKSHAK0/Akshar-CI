"""Protect the script coverage and literal encoding of the expanded Hindi corpus."""

from collections import Counter
from pathlib import Path
from unicodedata import category, normalize

CORPUS = Path(__file__).resolve().parents[1] / "corpus" / "hindi.tsv"
ROWS = [row.split("\t") for row in CORPUS.read_text(encoding="utf-8").splitlines()]


def test_hindi_inventory():
    assert len(ROWS) == 170
    for row in ROWS:
        assert len(row) == 2
        text, annotation = row
        assert text and text == text.strip()
        assert any("\u0900" <= ch <= "\u097f" for ch in text)
        assert "\ufffd" not in text
        group, separator, description = annotation.partition(" · ")
        assert group and separator and description.strip()
    texts = [text for text, _ in ROWS]
    assert len(set(texts)) == len(ROWS)
    assert set("०१२३४५६७८९ँंःािीुूृेैोौ़्।") <= set("".join(texts))
    assert any("English" in text for text in texts)
    assert any("₹" in text for text in texts)


def test_five_normalization_pairs_are_preserved_verbatim():
    counts = Counter(normalize("NFC", text) for text, _ in ROWS)
    assert len(counts) == 165
    assert Counter(counts.values()) == {1: 160, 2: 5}
    texts = {text for text, tag in ROWS if tag.startswith("normalization · ")}
    assert len(texts) == 10
    for codepoint in "फ़क़ख़ज़ड़":
        (legacy,) = [text for text in texts if codepoint in text]
        decomposed = normalize("NFD", legacy)
        assert legacy != decomposed
        assert decomposed in texts


def test_joiner_triads_and_breaks():
    texts = {text for text, _ in ROWS}
    for stem in ("अक्{}षर दिखाएँ", "शक्{}ति मापें", "प्{}रकाश बदलें"):
        for joiner in ("", "\u200c", "\u200d"):
            assert stem.format(joiner) in texts
    controls = Counter(ch for text in texts for ch in text if category(ch) == "Cf")
    assert controls == {"\u200b": 1, "\u200c": 3, "\u200d": 3}
    assert "चरण\u00a0१ पूरा हुआ" in texts
    assert sum(r"\n" in text for text in texts) == 5
    assert r"पता\nशहर\nपिन कोड" in texts
