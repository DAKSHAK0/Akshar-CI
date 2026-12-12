# Changes

## Unreleased

- Protect archived references, reject approvals for a different browser and block stale approvals after command-line errors.
- Detect transparent text fills and root opacity in the scanner and Chromium extension.
- Avoid reporting a second line when inline text changes size on the same line.
- Reject conflicting or repeated fixture IDs in the report explorer.

## v1.1.0

- Explore text and filter JSON results in a browser, inspect a tab with the Chromium extension and record mobile observations locally.
- Check script coverage, review shaping evidence and run Bengali, Gujarati, Tamil and Telugu fixture packs.
- Reproduce the Hindi page snapshot study and generate a Hindi review worksheet.
- Verify Python release checksums before an optional, manually authorized PyPI publication.

## v1.0.0

- Capture configured HTML pages and application routes across Chromium, Firefox and WebKit.
- Validate reference integrity, approve selected cases, archive prior versions and report changed inventory.
- Investigate typography with offline overlays, raw pixel heatmaps and layout evidence. Export JSON, JUnit and SARIF.
- Run 170 additional Hindi cases or use a custom TSV and font.
- Integrate with a reusable GitHub Action, browser matrix and container build.

### Migration

Rebuild reviewed reference snapshots with the new manifest format. The CLI keeps the original source launcher and demo IDs. Bundled fonts, notices and demo text now ship under `src/akshar/data/`. CI artifact names include the browser.

## v0.1.0

First Chromium demonstration with 150 fixtures, a clean control and five injected changes.

## Roadmap

Seek independent linguistic review, validate with more Hindi applications and real mobile devices, and expand script coverage with language-specific test corpora.
