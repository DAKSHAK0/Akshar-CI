"""Public capture behavior and small data-validation checks."""

import json
import os
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright

from akshar.render import DATA, _allowed, _rows, capture


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as pw:
        name = os.environ.get("AKSHAR_TEST_BROWSER", "chromium")
        options = {"executable_path": os.environ.get("AKSHAR_CHROME")} if name == "chromium" else {}
        instance = getattr(pw, name).launch(**options)
        yield instance
        instance.close()


def test_route_policy(tmp_path):
    base = (tmp_path / "app.html").as_uri()
    assert _allowed(base, (tmp_path / "local.css").as_uri())
    assert not _allowed(base, (tmp_path.parent / "other.html").as_uri())
    assert _allowed("https://example.org", "https://example.org/a")
    assert not _allowed("http://example.org", "http://example.org:9090")
    assert not _allowed("https://example.org", "http://example.org")


@pytest.mark.parametrize("invalid", ["", "broken", "\tfeature", "x\ty\nx\tz"])
def test_bad_corpus(tmp_path, invalid):
    corpus = tmp_path / "sample.tsv"
    corpus.write_text(invalid)
    with pytest.raises(ValueError):
        _rows(corpus, False)


def test_ids(tmp_path):
    corpus = tmp_path / "sample.tsv"
    # The decomposed and precomposed spellings must remain separate cases.
    lines = ["फ़\tnukta", "फ़\tprecomposed"]
    corpus.write_text("\n".join(lines))
    rows = _rows(corpus, False)
    assert rows[0][0] != rows[1][0]
    corpus.write_text("\n".join(reversed(lines)))
    assert _rows(corpus, False) == rows[::-1]
    with pytest.raises(ValueError):
        _rows(corpus, True)


def _capture(browser, dest: Path, config: dict, css: str = "") -> dict:
    capture(browser, dest, css, config)
    result = json.loads((dest / "index.json").read_text())
    assert len(result["cases"]) == len(list(dest.glob("*.png")))
    return result["cases"]


def test_measured_text(browser, tmp_path):
    app = tmp_path / "app.html"
    app.write_text(
        '<meta charset="utf-8"><label><span>स्थायी पता</span></label>'
        "<h2>एक पंक्ति<br>दूसरी पंक्ति</h2><button>दर्ज करें</button>"
        "<p>गलत �</p>"
    )
    config = {
        "font": str(DATA / "NotoSansDevanagari-Regular.ttf"),
        "base_url": app.as_uri(),
        "components": [{"name": tag, "selector": tag} for tag in ("label", "h2", "button", "p")],
        "viewports": [320],
    }
    normal = _capture(browser, tmp_path / "normal", config)
    assert normal["320-label"]["visible"]
    assert not normal["320-label"]["overflow"]
    assert normal["320-p"]["suspect_glyph"]
    assert "U+FFFD" in normal["320-p"]["glyph_evidence"]
    assert normal["320-h2"]["lines"] >= 2
    assert normal["320-button"]["advances"]
    if browser.browser_type.name == "chromium":
        assert normal["320-button"]["fonts"]

    changed = _capture(
        browser,
        tmp_path / "changed",
        config,
        "label span{visibility:hidden} h2{height:4px;overflow:hidden}"
        "button{font-size:42px;clip-path:inset(8px 0 0)}",
    )
    assert not changed["320-label"]["visible"]
    assert changed["320-h2"]["vertical_overflow"]
    assert changed["320-h2"]["clipped"]
    assert changed["320-button"]["clipped"]
    assert normal["320-button"]["advances"] != changed["320-button"]["advances"]


def test_missing_and_redirect(browser, tmp_path):
    app = tmp_path / "app.html"
    app.write_text("<p>sample</p>")
    component = {"name": "missing", "selector": "button"}
    config = {
        "base_url": app.as_uri(),
        "components": [component],
        "viewports": [320],
        "timeout": 1000,
    }
    cases = _capture(browser, tmp_path / "missing", config)
    assert cases["320-missing"]["missing"]
    component["route"] = "https://example.org/"
    with pytest.raises(ValueError, match="origin"):
        _capture(browser, tmp_path / "blocked", config)


def test_custom_matrix(browser, tmp_path):
    corpus = tmp_path / "cases.tsv"
    corpus.write_text("जाँचें\tcontrol\nदर्ज करें\tconjunct")
    config = {
        "viewports": [375],
        "scale": 2,
        "color_scheme": "dark",
        "font_weight": 600,
        "text_scale": 1.25,
        "corpus": str(corpus),
    }
    cases = _capture(browser, tmp_path / "matrix", config, "button {display:none}")
    assert len(cases) == 6
    for case in cases.values():
        assert case["visible"] == (case["component"] != "button")
        assert case["text"] == case["expected"]


def test_independent_glyph_mutations(browser, tmp_path):
    """Mutate a new font independently of the demo's font, family and code point."""
    from copy import deepcopy

    from fontTools.ttLib import TTFont

    from akshar.compare import compare

    corpus = tmp_path / "cases.tsv"
    corpus.write_text("क\tletter\nयं\tmark\nक्षि\tconjunct\nय\tcontrol")
    config = {"corpus": str(corpus), "viewports": [320]}
    normal = _capture(browser, tmp_path / "clean", config)
    assert not any(row["suspect_glyph"] for row in normal.values())
    with TTFont(DATA / "NotoSansDevanagari-Regular.ttf") as font:
        cmap = font.getBestCmap()
        table = font["glyf"]
        table[cmap[ord("क")]] = deepcopy(table[".notdef"])
        table[cmap[ord("ं")]].coordinates.translate((0, 300))
        broken = tmp_path / "mutation.ttf"
        font.save(broken)
    changed = _capture(browser, tmp_path / "mutation", dict(config, font=str(broken)))
    assert [row["text"] for row in changed.values() if row["suspect_glyph"]] == ["क"] * 3
    for row in changed.values():
        if row["text"] == "क":
            assert row["notdef_matches"] == ["U+0915"]
    result = compare(
        {"cases": normal}, {"cases": changed}, tmp_path / "clean", tmp_path / "mutation", {}
    )
    shifts = [
        item["text"]
        for item in result["failures"] + result["warnings"]
        if any("ink bounds" in d["message"] for d in item["diagnostics"])
    ]
    assert shifts == ["यं"] * 3
    # A legacy capture without ink bounds is still a valid comparison.
    legacy = deepcopy(normal)
    for row in legacy.values():
        for key in ("cluster_ink", "clusters", "loaded_family"):
            row.pop(key)
    assert not compare(
        {"cases": legacy}, {"cases": normal}, tmp_path / "clean", tmp_path / "clean", {}
    )["warnings"]


def test_demo_outline(browser, tmp_path):
    from akshar.render import FAULT_CSS

    cases = _capture(browser, tmp_path / "demo", {"viewports": [320]}, FAULT_CSS)
    assert {k: v["notdef_matches"] for k, v in cases.items() if v.get("notdef_matches")} == {
        "320-label-16": ["U+090A"]
    }


def test_restricted_script_policy(browser, tmp_path):
    app = tmp_path / "strict.html"
    app.write_text(
        """<meta charset="utf-8">
        <meta http-equiv="Content-Security-Policy" content="script-src 'none'">
        <p>संपर्क</p>"""
    )
    config = {
        "base_url": app.as_uri(),
        "components": [{"name": "line", "selector": "p"}],
        "viewports": [320],
        "font": str(DATA / "NotoSansDevanagari-Regular.ttf"),
    }
    item = _capture(browser, tmp_path / "strict", config)["320-line"]
    assert item["visible"] and item["loaded_family"] == "Main"
