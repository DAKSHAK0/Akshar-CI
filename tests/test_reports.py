"""Check the review artifacts without a network connection."""

import json
import os
import xml.etree.ElementTree as ET

import pytest
from PIL import Image
from playwright.sync_api import sync_playwright

from akshar.reports import write_reports


@pytest.fixture
def rendered(tmp_path):
    base = tmp_path / "before"
    candidate = tmp_path / "after"
    base.mkdir()
    candidate.mkdir()
    for folder, size in [(base, (290, 95)), (candidate, (250, 105))]:
        Image.new("RGB", size, "white").save(folder / "label.png")
    changed = {
        "id": "label",
        "component": "checkout",
        "selector": "label <test>",
        "browser": "firefox",
        "text": "भुगतान",
        "width": 320,
        "changed_pixels": 6250,
        "before": {"lines": 2},
        "after": {"lines": 1},
        "diagnostics": [
            {
                "code": "WRAP",
                "message": "Line count changed",
                "confidence": "high",
                "evidence": {"lines": 1},
                "suggestion": "Check wrapping",
            }
        ],
    }
    payload = "<script>alert(1)</script>\x01"
    warning = {"id": "../private", "text": payload, "width": 800, "component": payload}
    Image.new("RGB", (3, 3)).save(tmp_path / "private.png")
    write_reports(
        {
            "total": 3,
            "passed": ["ok"],
            "failures": [changed],
            "warnings": [warning],
            "environment": {"browser": "firefox", "details": {"language": "hi"}},
        },
        tmp_path,
        base,
        candidate,
    )
    return tmp_path


def test_reports_escape_text_and_handle_missing_images(rendered):
    page = (rendered / "report.html").read_text()
    assert "<script>alert" not in page
    assert "&lt;script&gt;" in page
    assert "Capture unavailable" in page
    assert "भुगतान" in page
    assert page.count("data:image/png;base64,") == 3
    suite = ET.parse(rendered / "report.xml").getroot()
    assert len(suite) == 3
    assert suite.get("failures") == "1"
    assert suite.findtext("testcase/failure") == "WRAP Line count changed"
    results = json.loads((rendered / "report.sarif").read_text())["runs"][0]["results"]
    assert [r["level"] for r in results] == ["error", "warning"]


def test_failed_run(tmp_path):
    write_reports({"error": "Capture failed <control>"}, tmp_path, None, None)
    assert "Capture failed &lt;control&gt;" in (tmp_path / "report.html").read_text()
    assert ET.parse(tmp_path / "report.xml").getroot().get("errors") == "1"
    run = json.loads((tmp_path / "report.sarif").read_text())["runs"][0]
    assert run["invocations"][0]["executionSuccessful"] is False


def test_report_controls(rendered):
    with (
        sync_playwright() as playwright,
        playwright.chromium.launch(executable_path=os.getenv("AKSHAR_CHROME")) as browser,
    ):
        page = browser.new_page(offline=True, viewport={"width": 320, "height": 650})
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto((rendered / "report.html").as_uri())
        assert page.locator("#count").inner_text() == "2 of 2 findings"
        page.locator("#query").fill("भुगतान")
        assert page.locator("article:visible").count() == 1
        page.locator(".mode").select_option("split")
        page.locator("input[type=range]").press("ArrowRight")
        assert page.locator(".slider output").inner_text() == "51%"
        page.locator(".mode").select_option("heat")
        page.locator(".zoom").select_option("2")
        assert page.locator(".legend").is_visible()
        heatmap = page.locator(".heat figure:nth-child(3) img")
        heatmap.scroll_into_view_if_needed()
        heatmap.evaluate("img => img.decode()")
        assert heatmap.evaluate("img => img.naturalWidth > 0")
        assert page.locator(".heat img:visible").count() == 1
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.locator("[data-field=status]").select_option("warning")
        assert page.locator("#count").inner_text() == "0 of 2 findings"
        assert not errors


def test_finding_without_captures(tmp_path):
    result = {"total": 1, "failures": [{"id": "empty"}]}
    write_reports(result, tmp_path, tmp_path, tmp_path)
    page = (tmp_path / "report.html").read_text()
    assert page.count("Capture unavailable") == 2
    assert "AKSHAR-DIFF" in page
