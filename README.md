# Akshar CI

[![Akshar rendering checks on main](https://github.com/DAKSHAK0/Akshar-CI/actions/workflows/render.yml/badge.svg?branch=main)](https://github.com/DAKSHAK0/Akshar-CI/actions/workflows/render.yml)
[![Release v0.1.0](https://img.shields.io/badge/release-v0.1.0-blue)](https://github.com/DAKSHAK0/Akshar-CI/releases/tag/v0.1.0)

Catch changes in how Hindi text renders inside a button, a form label with an associated input, and a heading. Akshar CI captures each real HTML fixture in headless Chromium at 320 and 800 CSS pixels. The 25 annotated strings in [the corpus](src/akshar/data/corpus.tsv) produce 150 comparisons per candidate.

## v0.1.0 release reports

[Browse the reports on GitHub Pages](https://dakshak0.github.io/Akshar-CI/).

| Comparison | HTML report | JSON results |
| --- | --- | --- |
| Clean control · all 150 fixtures matched | [Preview in browser](https://dakshak0.github.io/Akshar-CI/v0.1.0/control-report.html) · [Download HTML](https://github.com/DAKSHAK0/Akshar-CI/releases/download/v0.1.0/control-report.html) | [Download JSON](https://github.com/DAKSHAK0/Akshar-CI/releases/download/v0.1.0/control-report.json) |
| Injected regressions · five expected changes | [Preview in browser](https://dakshak0.github.io/Akshar-CI/v0.1.0/injected-report.html) · [Download HTML](https://github.com/DAKSHAK0/Akshar-CI/releases/download/v0.1.0/injected-report.html) | [Download JSON](https://github.com/DAKSHAK0/Akshar-CI/releases/download/v0.1.0/injected-report.json) |

## Run the demo

From this directory on x86-64 Linux with Python 3.12, venv, Node.js 20+ and npm:

```sh
sh reproduce.sh
```

The first run downloads Python packages and a locked Linux Chromium package. Subsequent renders use local assets. Open `out/check/injected/report.html` to compare the before/after crops, or inspect its sibling `report.json` for fixture IDs, changed-pixel counts, bounding boxes, overflow, line counts and CSS font stacks. The HTML embeds the images. The clean control report is in `out/check/control/`.

The demo exits successfully only when the healthy repeat matches and the injected differences occur in exactly five fixtures. The clipped upper marks on button 01 and the missing-glyph outline on label 16 each appear at both widths. Heading 24 loses its second line and overflows at 320 px.

## Download reports from GitHub Actions

Sign in to GitHub, open [Akshar rendering checks](https://github.com/DAKSHAK0/Akshar-CI/actions/workflows/render.yml), and select the run for your commit or pull request. On the run’s **Summary** page, scroll to **Artifacts** and download **akshar-render-reports**.

Extract the ZIP. Open `control/report.html` for the clean comparison or `injected/report.html` for the before-and-after crops of the deliberate regressions. Each folder also contains a `report.json` with fixture-level results.

## Check a stylesheet in CI

After setup, run the following from the project root. Keep the reference directory from an approved render as a CI artifact. Use a fresh path for a deliberate baseline update.

```sh
export AKSHAR_CHROME="$(node -e "require('@sparticuz/chromium').executablePath().then(console.log)")"
.venv/bin/python akshar.py baseline --baseline out/approved
.venv/bin/python akshar.py check --baseline out/approved --css candidate.css --out out/review
```

The check returns 0 for a match and 1 for a rendering difference. Setup or capture errors also fail the process. Omit `--css` for a clean control, or use `--inject` to exercise the failure path. Target `.component`, tags or stable IDs such as `#label-16`. Supply trusted local CSS. Use the bundled offline assets for reproducibility.

## What counts as a change

The checker compares RGB pixels exactly and records DOM range line counts, horizontal overflow and the computed font-family declaration. Both sides use the same bundled font, browser version, device scale factor of 1 and Hindi locale. It waits for web fonts before capture. The diagnostic font deliberately draws the font’s missing-glyph outline for ऊ (U+090A), simulating a visible tofu box while controlling fallback.

A difference needs human review. Pixel diffs also catch intentional design changes and can vary across OS graphics stacks. A persistent defect present in both renders can pass. The font-family value is a CSS declaration, not proof of the glyph source. Fixed 164 px crops bound the comparison area. This corpus exercises selected marks, conjuncts, punctuation, numerals and explicit or natural line breaks. It has not had native-speaker review. No live Hindi product or other browser was audited.

## Related work and font credits

- [W3C Devanagari Layout Requirements](https://www.w3.org/International/ilreq/devanagari/) provides context on script layout and line breaking. This fixture set is not a conformance suite.
- [FontBakery](https://github.com/fonttools/fontbakery) runs QA checks on fonts. Akshar CI tests a font as rendered with component CSS.
- [Diffenator2](https://github.com/googlefonts/diffenator2) compares fonts and their rendering. Here the comparison unit is a named UI component at a specific viewport.
- Noto Sans Devanagari Regular is bundled under the SIL Open Font License 1.1. Google copyright and license text are in [fonts/copyright](src/akshar/data/copyright). AksharDiagnostic is an OFL derivative produced by [make_fixture.py](fonts/make_fixture.py); only its test outline, metrics and naming are changed.
