"""Drive the static lab offline with a real Chromium instance."""

import json
import os
from pathlib import Path

import pytest
from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def page():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("AKSHAR_CHROME"))
        tab = browser.new_page(viewport={"width": 320, "height": 780})
        errors = []
        tab.on("pageerror", lambda error: errors.append(error))
        tab.on(
            "request",
            lambda request: (
                errors.append(request.url) if not request.url.startswith("file:") else None
            ),
        )
        tab.goto((ROOT / "dashboard/index.html").as_uri())
        yield tab
        browser.close()
        assert not errors


def test_live_layout(page):
    expect(page.locator("#points")).to_contain_text("U+0915")
    page.select_option("#sample", "bn")
    expect(page.locator("#box")).to_contain_text("আপনার")
    page.fill("#copy", "एक दो तीन " * 30)
    page.press("#width", "Home")
    expect(page.locator("#box")).to_have_css("width", "96px")
    expect(page.locator("#overY")).not_to_have_text("0 px")
    page.uncheck("#wrap")
    expect(page.locator("#lines")).to_have_text("1")
    expect(page.locator("#overX")).not_to_have_text("0 px")
    page.fill("#copy", "अ")
    expect(page.locator("#status")).to_have_text("No layout overflow")
    page.click("button[type=reset]")
    expect(page.locator("#box")).to_have_css("width", "320px")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


def test_reports(page):
    page.click("a[href='#reports']")
    file = page.locator("#file")
    file.set_input_files(ROOT / "demo/report.json")
    expect(page.locator("#message")).to_contain_text("150 checks")
    page.fill("#query", "जाँचें")
    expect(page.locator("#rows")).to_contain_text("320-button-01")

    def load(data):
        file.set_input_files(
            {
                "name": "report.json",
                "mimeType": "application/json",
                "buffer": json.dumps(data).encode(),
            }
        )

    attack = "<img src=https://example.com onerror=alert(1)>"
    load(
        {
            "total": 28,
            "passed": ["ok"],
            "failures": [{"id": str(i)} for i in range(26)],
            "warnings": [{"id": "label", "text": attack, "diagnostics": [{"code": "font-change"}]}],
        }
    )
    expect(page.locator("#rows details")).to_have_count(25)
    page.click("#more")
    expect(page.locator("#rows details")).to_have_count(27)
    page.select_option("#filter", "Warning")
    page.fill("#query", "font-change")
    page.click("#rows summary")
    expect(page.locator("#rows p")).to_contain_text(attack)
    expect(page.locator("img")).to_have_count(0)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    load({"total": 0, "failures": [{"id": "oops"}]})
    expect(page.locator("#message")).to_contain_text("Invalid")
    expect(page.locator("#review")).to_be_hidden()


def test_report_integrity(page):
    page.click("a[href='#reports']")
    file = page.locator("#file")

    def load(data):
        file.set_input_files(
            {
                "name": "report.json",
                "mimeType": "application/json",
                "buffer": json.dumps(data).encode(),
            }
        )

    valid = {"total": 2, "failures": [{"id": "320-pay"}], "warnings": [], "passed": ["800-pay"]}
    for values in [
        {"passed": ["320-pay"]},
        {"passed": [], "warnings": [{"id": "320-pay"}]},
        {"passed": ["800-pay", "800-pay"], "failures": []},
        {"passed": [], "failures": [{"id": "x"}, {"id": "x"}]},
        {"passed": [None]},
        {"passed": [" "]},
        {"failures": [{"id": "bad/id"}]},
        {"passed": []},
        {"total": 2.5},
        {"total": -1},
        {"total": "2"},
        {"warnings": {}},
        {"failures": None},
    ]:
        load(valid)
        expect(page.locator("#review")).to_be_visible()
        load({**valid, **values})
        expect(page.locator("#message")).to_contain_text("Invalid")
        expect(page.locator("#review")).to_be_hidden()
        expect(page.locator("#rows details")).to_have_count(0)
