"""Exercise the portable probe using emulation, never asserting physical-device coverage."""

import json
import os
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

PAGE = Path(__file__).resolve().parents[1] / "mobile" / "index.html"


def test_emulated_phone_probe(tmp_path):
    engine = os.getenv("AKSHAR_TEST_BROWSER", "chromium")
    profile = "iPhone 13" if engine == "webkit" else "Pixel 5"
    with sync_playwright() as pw:
        options = dict(pw.devices[profile])
        options.pop("default_browser_type", None)
        if engine == "firefox":
            options.pop("is_mobile", None)
        launch = {"executable_path": os.getenv("AKSHAR_CHROME")} if engine == "chromium" else {}
        browser = getattr(pw, engine).launch(**launch)
        page = browser.new_page(**options)
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(PAGE.as_uri())
        page.locator("#save:enabled").wait_for()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert page.locator("#source").input_value() == "unknown"
        page.locator("#source").select_option("emulated")
        first = page.locator("section select").first
        first.select_option("expected")
        with page.expect_download() as download:
            page.locator("#save").click()
        target = tmp_path / "probe.json"
        download.value.save_as(target)
        report = json.loads(target.read_text())
        assert report["schema"] == "akshar-mobile/1"
        assert report["environmentSelfReported"] == "emulated"
        assert report["width"] == options["viewport"]["width"]
        assert report["pixelRatio"] == options["device_scale_factor"]
        samples = report["samples"]
        assert [s["review"] for s in samples] == ["expected"] + ["unreviewed"] * 3
        assert [s["horizontalOverflow"] for s in samples] == [False, False, False, True]
        assert all(not s["verticalOverflow"] for s in samples)
        assert samples[2]["lineCount"] >= 2
        page.set_viewport_size({"width": 320, "height": 700})
        expect(first).to_have_value("unreviewed")
        assert not errors
        browser.close()
