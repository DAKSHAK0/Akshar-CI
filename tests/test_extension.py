"""Run the scanner and popup in Chromium. Only the toolbar permission bridge is stubbed."""

import json
import os
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
EXT = ROOT / "extension"
DEMO = ROOT / "examples" / "checkout"
SCAN = (EXT / "scan.js").read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as playwright:
        instance = playwright.chromium.launch(executable_path=os.getenv("AKSHAR_CHROME"))
        yield instance
        instance.close()


@pytest.fixture
def page(browser):
    tab = browser.new_page()
    yield tab
    tab.close()


def test_permission_boundary():
    manifest = json.loads((EXT / "manifest.json").read_text())
    assert manifest["manifest_version"] == 3
    assert sorted(manifest["permissions"]) == ["activeTab", "scripting"]
    assert not set(manifest).intersection(
        {
            "host_permissions",
            "optional_host_permissions",
            "optional_permissions",
            "content_scripts",
            "background",
        }
    )
    assert manifest["action"]["default_popup"] == "popup.html"


@pytest.mark.parametrize("width", [320, 800])
def test_checkout(page, width):
    page.set_viewport_size({"width": width, "height": 800})
    page.goto((DEMO / "index.html").as_uri())
    assert page.evaluate(SCAN) == {
        "checked": 5,
        "flagged": 0,
        "limited": False,
        "width": width,
        "findings": [],
    }
    page.add_style_tag(path=DEMO / "regression.css")
    markup = page.content()
    results = page.evaluate(SCAN)
    expected = {"LABEL": ["Hidden text"], "BUTTON": ["Possible clipping"]}
    if width == 320:
        expected["H1"] = ["Horizontal overflow"]
    assert results["flagged"] == len(expected)
    assert {
        page.locator(row["selector"]).evaluate("el => el.tagName"): row["reasons"]
        for row in results["findings"]
    } == expected
    assert page.content() == markup


def test_multiple_scripts_and_privacy(page):
    page.set_content("""
        <div hidden><span id="private">पता</span></div>
        <p>বাংলা</p><p>ગુજરાતી</p><p>தமிழ்</p><p>తెలుగు�</p>
        <textarea>पता</textarea><div contenteditable><span>पता</span></div>
        <p>English</p>
    """)
    result = page.evaluate(SCAN)
    assert result["checked"] == 5
    assert result["flagged"] == 2
    assert [row["reasons"] for row in result["findings"]] == [
        ["Hidden text"],
        ["Replacement character"],
    ]
    for private in ("private", "पता", "తెలుగు"):
        assert private not in str(result)


def test_scan_limits(page):
    page.set_content("<div hidden>क</div>" * 501)
    result = page.evaluate(SCAN)
    assert result["limited"]
    assert result["checked"] == result["flagged"] == 500
    assert len(result["findings"]) == 50


def test_popup_click_rescan_and_denial(page):
    page.goto((DEMO / "index.html").as_uri())
    page.add_style_tag(path=DEMO / "regression.css")
    result = page.evaluate(SCAN)
    page.add_init_script("""
        window.chrome ??= {};
        window.chrome.tabs = {query: async q => q.active && q.currentWindow ? [{id: 42}] : []};
        window.chrome.scripting = {executeScript: async args => {
          window.request = args;
          if (!window.results) throw new Error("Denied");
          return [{result: window.results}];
        }};
    """)
    page.goto((EXT / "popup.html").as_uri())
    assert page.evaluate("window.request") is None
    page.evaluate("r => window.results = r", result)
    page.locator("#scan").click()
    page.wait_for_selector('#status[data-state="ready"]')
    assert page.evaluate("window.request") == {"target": {"tabId": 42}, "files": ["scan.js"]}
    assert "2 of 5" in page.locator("#status").inner_text()
    assert page.locator("li").count() == 2
    page.evaluate("window.results = null")
    page.locator("#scan").click()
    page.wait_for_selector('#status[data-state="error"]')
    assert page.locator("li").count() == 0
    assert page.locator("#scan").is_enabled()


@pytest.mark.parametrize(
    "style,child,hidden",
    [
        ("color: rgba(255,0,0,0)", "", True),
        ("color: color(display-p3 1 0 0 / 0)", "", True),
        ("-webkit-text-fill-color: transparent", "", True),
        ("color: transparent", "color: blue", False),
        ("color: transparent", "-webkit-text-fill-color: blue", False),
        ("color: rgba(0,0,0,.5)", "", False),
        ("opacity: 0", "color: blue", True),
        ("content-visibility: hidden", "color: blue", True),
    ],
)
def test_effective_text_visibility(page, style, child, hidden):
    page.set_content(f'<html style="{style}"><body><p style="{child}">नमस्ते</p></body></html>')
    result = page.evaluate(SCAN)
    assert result["checked"] == 1
    assert result["flagged"] == int(hidden)
    if hidden:
        assert result["findings"][0]["reasons"] == ["Hidden text"]
