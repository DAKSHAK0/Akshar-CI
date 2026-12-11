"""Exercise activeTab with the real Chromium extension on an isolated checkout page."""

from pathlib import Path

from playwright.sync_api import expect, sync_playwright


def test_toolbar():
    root = Path(__file__).resolve().parents[1]
    with sync_playwright() as pw:
        ctx = pw.chromium.launch_persistent_context(
            "",
            channel="chromium",
            args=["--enable-unsafe-extension-debugging"],
            ignore_default_args=["--disable-extensions"],
        )
        cdp = ctx.browser.new_browser_cdp_session()
        eid = cdp.send("Extensions.loadUnpacked", {"path": str(root / "extension")})["id"]
        p = ctx.pages[0]
        p.route(
            "https://checkout.test/**",
            lambda route: route.fulfill(
                path=root / "examples" / "checkout" / "index.html",
                content_type="text/html",
            ),
        )
        p.goto("https://checkout.test/")
        popup = ctx.new_page()
        popup.goto(f"chrome-extension://{eid}/popup.html")
        p.bring_to_front()
        popup.locator("#scan").evaluate("b=>b.click()")
        expect(popup.locator("#status")).to_contain_text("Page unavailable")
        targets = cdp.send("Target.getTargets", {"filter": [{"type": "tab"}]})["targetInfos"]
        target = next(t for t in targets if "checkout.test" in t["url"])
        cdp.send("Extensions.triggerAction", {"id": eid, "targetId": target["targetId"]})
        popup.locator("#scan").evaluate("b=>b.click()")
        expect(popup.locator("#status")).to_contain_text("0 of 5")
        p.locator("label").first.evaluate("e=>e.style.visibility='hidden'")
        popup.locator("#scan").evaluate("b=>b.click()")
        expect(popup.locator("#issues")).to_contain_text("Hidden text")
        ctx.close()
