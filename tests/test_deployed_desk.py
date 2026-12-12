"""One-time post-deployment verification for the public review desk."""

from hashlib import sha256

from playwright.sync_api import expect, sync_playwright


def test_public_desk_file(tmp_path):
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page()
        page.goto("https://dakshak0.github.io/Akshar-CI/", wait_until="domcontentloaded")
        link = page.get_by_role("link", name="Download for offline use", exact=False)
        expect(link).to_have_count(1)
        with page.expect_download(timeout=60000) as event:
            link.click()
        file = event.value
        assert file.suggested_filename == "Akshar-Hindi-Review.html"
        assert file.failure() is None
        assert (
            sha256(file.path().read_bytes()).hexdigest()
            == "a41180676210758443ec56d40400378d93e9289042aee2de17fa680d90a4092f"
        )
        page.context.set_offline(True)
        local = tmp_path / "desk.html"
        file.save_as(local)
        page.goto(local.as_uri())
        expect(page.locator("#count")).to_contain_text("0 of 1020 reviewed")
        page.locator("#next").click()
        expect(page.locator("#jump")).to_have_value("2")
        browser.close()
