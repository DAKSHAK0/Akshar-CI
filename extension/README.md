# Akshar CI for Chromium

Inspect a page at its current width. This is a manual triage tool for Devanagari, Bengali, Gujarati, Tamil and Telugu. Use the Python CLI for repeatable baseline comparisons and CI reports.

## Try it locally

1. Open `chrome://extensions`, enable **Developer mode**, choose **Load unpacked** and select this directory containing `manifest.json`. If you downloaded the ZIP, extract it first.
2. From the repository root run `python -m http.server 8000 --bind 127.0.0.1 --directory examples/checkout` and open [the checkout demo](http://127.0.0.1:8000/).
3. Choose **Akshar CI** from the extensions menu, then **Inspect page**. Expect five elements and no warnings in a typical desktop layout.
4. For a negative control, open DevTools, add `visibility: hidden` to the label in the Styles pane and inspect again. The result includes **Hidden text** and a CSS selector you can paste into the Elements panel search. Reload to undo the change.

## What to review

- Hidden text can indicate a suppressed label or an intentionally inactive panel. The inspector checks the effective text fill, including inherited transparency, and ancestor styles that suppress rendering. Text drawn with a background image, stroke or shadow can still be visible through a transparent fill.
- Horizontal or vertical overflow means a text range extends more than one CSS pixel outside its element or a clipping ancestor. A clip path alone raises a possible clipping warning.
- A replacement character (U+FFFD) in a matching text node suggests checking the source encoding.

The scan uses DOM ranges and computed styles. It cannot confirm missing font glyphs, correct shaping, pixel-level clipping or whether a line break is appropriate. It can miss paint outside a range and flag deliberate design choices. Selectors can change when the DOM changes.

## Scope and privacy

The popup uses [activeTab](https://developer.chrome.com/docs/extensions/develop/concepts/activeTab) and [scripting](https://developer.chrome.com/docs/extensions/reference/api/scripting) after your click. No host list, background process, screenshot, storage or upload is involved. Only counts, viewport width, structural selectors and diagnostic messages return to the popup. Closing it discards results.

Only main-frame body text is inspected. Frames, shadow roots, canvas, generated content, inputs, textareas, selects and editable regions are excluded. Browser-internal pages restrict extension access. The scan stops at 10,000 text nodes or 500 matching parent elements. Up to 50 findings appear.

## Test and package

With the project's development dependencies and Playwright Chromium installed, run `pytest -q tests/test_extension.py` from the repository root. Tests use real Chromium layout and simulate the toolbar permission bridge for the popup. Use the manual steps above to check browser installation and permissions.

Build the unpacked-extension archive from the repository root with Python's standard library.

```sh
cd extension
python -m zipfile -c ../akshar-extension.zip manifest.json popup.html popup.css popup.js scan.js
```
