"""One read-only visit per public page. Only report geometry flags."""

from playwright.sync_api import Error, sync_playwright
from validate import SITES

from akshar.render import MEASURE

keys = ["visible", "lines", "overflow", "vertical_overflow", "clipped", "font_failed"]
with sync_playwright() as pw:
    browser = pw.chromium.launch()
    for url, (tag, phrase) in SITES.items():
        with browser.new_context(
            locale="hi-IN",
            viewport={"width": 320, "height": 850},
            accept_downloads=False,
            service_workers="block",
        ) as ctx:
            page = ctx.new_page()
            page.set_default_timeout(6000)
            try:
                resp = page.goto(url, wait_until="domcontentloaded", timeout=30000)
                if not resp or not resp.ok:
                    print("OBS", url, "status", resp.status if resp else 0)
                    continue
                for width in (320, 800):
                    page.set_viewport_size({"width": width, "height": 850})
                    page.wait_for_timeout(1200)
                    page.evaluate(
                        "Promise.race([document.fonts.ready.then(()=>true),new Promise(r=>setTimeout(()=>r(false),4000))])"
                    )
                    loc = page.locator(tag).filter(has_text=phrase)
                    if not loc.count():
                        loc = page.locator("h1,h2,h3,button,a,p").filter(
                            has_text=__import__("re").compile("[अ-ह]")
                        )
                        exact = False
                    else:
                        exact = True
                    target = next((el for el in loc.all()[:25] if el.is_visible()), None)
                    if target is None:
                        print("OBS", url, width, "no visible sample")
                        continue
                    data = target.evaluate(MEASURE, False)
                    print(
                        "OBS",
                        url,
                        width,
                        "exact" if exact else "alternate",
                        {k: int(data[k]) for k in keys},
                    )
            except Error as error:
                print("OBS", url, type(error).__name__)
    browser.close()
