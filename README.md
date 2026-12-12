# Akshar CI

[![Rendering checks](https://github.com/DAKSHAK0/Akshar-CI/actions/workflows/render.yml/badge.svg?branch=main)](https://github.com/DAKSHAK0/Akshar-CI/actions/workflows/render.yml)
[![Releases](https://img.shields.io/github/v/release/DAKSHAK0/Akshar-CI)](https://github.com/DAKSHAK0/Akshar-CI/releases)

Catch changes to Hindi text in real web components. Compare an approved screenshot with a proposed layout, inspect glyph and wrapping evidence, and review an offline visual diff. Run the same checks in Chromium, Firefox and WebKit, keeping a separate reference for each browser.

**[Browse the live reports](https://dakshak0.github.io/Akshar-CI/)** · [Hindi checkout example](examples/checkout/) · [CI integration](docs/ci.md)

## Explore v1.1

- [Try the typography lab](https://dakshak0.github.io/Akshar-CI/dashboard/). Enter Hindi text, reduce the width, then disable wrapping to see when text overflows. [Open a report](https://dakshak0.github.io/Akshar-CI/dashboard/#reports) to filter a local JSON file. Both tools run in your browser.
- [Check a phone](https://dakshak0.github.io/Akshar-CI/mobile/) and export your observations using the [device guide](mobile/README.md). Browser emulation has been tested. Physical devices still need review.
- Inspect a page on demand with the [Chromium extension](extension/README.md). Download the extension ZIP from [GitHub Releases](https://github.com/DAKSHAK0/Akshar-CI/releases), extract it and load it unpacked.
- [Run five language packs](docs/languages.md) or generate a review sheet. Bengali, Gujarati, Tamil and Telugu each add 96 cases. Use a matching font for each script.
- Read the [diagnostic guide](docs/rendering.md) and [public Hindi page study](validation/). The study uses static extracts with a controlled font. It cannot confirm defects in the live sites.

## Try the demo

From a fresh checkout on x86-64 Linux with Python 3.12, venv, Node.js 20+ and npm, run `sh reproduce.sh`. This convenience script uses the original npm Chromium build. Open `out/check/injected/report.html` for the deliberate regressions and `out/check/control/report.html` for the healthy repeat.

Each comparison covers 25 Hindi strings in buttons, labels and headings at 320 and 800 CSS pixels. The demo requires 150 controls to match and exactly five visible differences. It clips marks on a button, shows a missing-glyph outline on a label, and forces a heading onto one overflowing line at 320 px.

## Install the CLI

Use Python 3.11 or newer and a fresh virtual environment. From this checkout, install the package and your chosen browsers.

```sh
python -m pip install .
python -m playwright install --with-deps chromium firefox webkit
akshar doctor
akshar demo --browser firefox --out out/firefox
```

## Test your application

Start with the included local checkout page. The final command should exit 1 and report five changes across ten fixtures.

```sh
akshar baseline --config examples/checkout/akshar.yml --baseline out/approved
akshar check --config examples/checkout/akshar.yml --baseline out/approved --out out/clean
akshar check --config examples/checkout/akshar.yml --baseline out/approved --out out/review --css examples/checkout/regression.css
```

Open `out/review/report.html` to zoom, overlay the screenshots or inspect a heatmap. The same directory includes JSON, JUnit XML and SARIF. Treat possible clipping, fallback and changing grapheme widths as review cues. Pixel changes above your configured tolerance fail a check. Font metadata alone produces a warning.

For your own app run `akshar init`, then edit the URL, routes and CSS selectors in `akshar.config.yml`. Target a rendered page in React or Next.js, or use a Storybook iframe URL. Wait for a stable application state before capture. Use authorized test pages and synthetic data. See [security boundaries](docs/security.md).

| Command | Purpose |
| --- | --- |
| `akshar scan ./index.html` | Inspect visible text and layout without a reference |
| `akshar baseline` | Capture a fresh approved directory |
| `akshar check --css proposed.css` | Compare with that reference |
| `akshar report` | Print the latest comparison report URL |
| `akshar approve --id 320-pay` | Accept one reviewed fixture from the latest check |

If a check fails argument or configuration validation (for example, a misspelled browser or a missing CSS file), Akshar marks the previous candidate in the resolved output directory as stale. The files remain available for troubleshooting. Both `akshar report` and `akshar approve` refuse that result. Fix the configuration and rerun `akshar check` with the same output directory before reviewing again. Use an explicit `--out` when the configuration file itself may be unreadable.

Approval without IDs accepts the whole comparison. The selected browser must match the captures. Omit it from both the command and the configuration to use the recorded browser. Approval moves the previous revision to a sibling directory such as `out/approved.history`. Reserve that directory and its contents for backups. Keep approved snapshots under review and back them up. Use new paths for each environment. Recreate v0.1 references after reviewing the same source revision because v1 verifies snapshot manifests and PNG checksums.

Exit codes are 0 for success, 1 for detected regressions, 2 for invalid arguments or configuration, 3 for execution errors and 4 for invalid or incompatible snapshots. The demo treats its five deliberate failures as an expected test result.

## Project guides

- [Configuration and CLI options](docs/config.md) and [architecture](docs/architecture.md)
- [Rendering evidence and limitations](docs/rendering.md) and [170 additional Hindi cases](corpus/README.md)
- [Benchmark methodology and results](benchmarks/README.md)
- [Reusable Action, artifacts, Docker and releases](docs/ci.md)
- [Contributing](CONTRIBUTING.md) and [release history](CHANGELOG.md)

The corpus has not had native-speaker review. A reference can contain persistent errors and a visual difference can be intentional. Review the text and images before approving any baseline.

## v0.1.0 release reports

[Browse the reports on GitHub Pages](https://dakshak0.github.io/Akshar-CI/).

| Comparison | HTML report | JSON results |
| --- | --- | --- |
| Clean control · all 150 fixtures matched | [Preview in browser](https://dakshak0.github.io/Akshar-CI/v0.1.0/control-report.html) · [Download HTML](https://github.com/DAKSHAK0/Akshar-CI/releases/download/v0.1.0/control-report.html) | [Download JSON](https://github.com/DAKSHAK0/Akshar-CI/releases/download/v0.1.0/control-report.json) |
| Injected regressions · five expected changes | [Preview in browser](https://dakshak0.github.io/Akshar-CI/v0.1.0/injected-report.html) · [Download HTML](https://github.com/DAKSHAK0/Akshar-CI/releases/download/v0.1.0/injected-report.html) | [Download JSON](https://github.com/DAKSHAK0/Akshar-CI/releases/download/v0.1.0/injected-report.json) |

## License and related work

The project code is under the [MIT License](LICENSE). Bundled fonts retain their separate licenses.

- [W3C Devanagari Layout Requirements](https://www.w3.org/International/ilreq/devanagari/) provides context on script layout and line breaking. This fixture set is not a conformance suite.
- [FontBakery](https://github.com/fonttools/fontbakery) runs QA checks on fonts. Akshar CI tests a font as rendered with component CSS.
- [Diffenator2](https://github.com/googlefonts/diffenator2) compares fonts and their rendering. Here the comparison unit is a named UI component at a specific viewport.
- Noto Sans Devanagari Regular is bundled under the SIL Open Font License 1.1. Google copyright and license text are in [fonts/copyright](src/akshar/data/copyright). AksharDiagnostic is an OFL derivative produced by [make_fixture.py](fonts/make_fixture.py); only its test outline, metrics and naming are changed.
