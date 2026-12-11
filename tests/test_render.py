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
