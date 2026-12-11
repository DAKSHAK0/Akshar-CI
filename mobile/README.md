# Check rendering on a phone

1. Open the [phone rendering check](https://dakshak0.github.io/Akshar-CI/mobile/) in Chrome on an Android phone or Safari on an iPhone. You can also serve this directory locally with `python -m http.server 8000 --directory mobile` and open the computer’s LAN address on a trusted network.
2. Select the testing environment. Start in portrait at default text size. Record the phone model, OS, browser version and text size alongside your evidence.
3. Inspect the button’s upper marks, the label’s conjuncts and the heading’s line breaks. Look for missing glyphs, clipping or collisions. The yellow control repeats the heading with deliberate horizontal clipping. Mark each result, leaving uncertain samples unreviewed.
4. Capture screenshots and tap **Save JSON evidence**. If the browser previews the file, use its share menu to save it. Repeat in landscape and with enlarged text. Width or sample layout changes clear prior reviews, so save each run before rotating or resizing.

The page uses system fonts. It exports a local `akshar-mobile/1` file containing a timestamp, browser user agent, self-reported environment, viewport, pixel ratio, measurements and manual choices. No results are uploaded. Check screenshots and browser metadata for private information before sharing.

Overflow means the scroll dimension exceeds the client dimension by more than one CSS pixel. Line counts estimate distinct rounded text rectangle tops. Browser fallback and mixed fonts can skew these counts. The CSS family cannot identify the actual glyph font. Geometry alone cannot verify shaping, mark clipping, language quality or physical hardware.

## Automated smoke test

With project dependencies and the corresponding Playwright browsers installed, run from the repository root.

```sh
pytest -q tests/test_mobile.py
AKSHAR_TEST_BROWSER=webkit pytest -q tests/test_mobile.py
AKSHAR_TEST_BROWSER=firefox pytest -q tests/test_mobile.py
```

Chromium uses the Pixel 5 profile and WebKit uses iPhone 13. Firefox uses Pixel 5 viewport and scale settings without mobile layout emulation. These checks cover layout, control overflow, review reset and the downloaded JSON. Physical Android and iOS results remain unverified.
