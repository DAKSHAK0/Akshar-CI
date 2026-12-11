# How Akshar CI works

The command-line interface passes one validated configuration to a synchronous Playwright session. Each run selects one browser. Separate CI jobs can use distinct browsers and snapshots.

1. **Inputs.** `cli.py` handles command arguments and delegates YAML validation to `config.py`. The configuration selects the generated Hindi fixtures or an application, selectors and widths. Keep component names stable across revisions.
2. **Capture.** `render.py` renders buttons, labels and headings in batches or navigates to configured routes. It waits for web fonts, suppresses animations, measures DOM text and layout, and saves PNG crops in CSS pixels. Application IDs combine width and component name. The bundled demonstration keeps its numbered IDs. Custom corpus IDs incorporate a digest of the string.
3. **Snapshot.** `runner.py` records platform information and the CI revision when supplied. `storage.py` seals each case with the PNG digest, stores a revision in `index.json` and hashes that manifest in `index.sha256`. Keep each inventory and its images together.
4. **Comparison.** `compare.py` evaluates current measurements, compares the union of IDs and computes RGB changes and bounds over aligned images. The threshold applies to the largest channel difference per pixel. The pixel budget applies after thresholding. Size changes receive separate treatment. A scan evaluates current measurements without a reference.
5. **Review.** `reports.py` renders offline HTML, JUnit and SARIF alongside the runner’s JSON result. Warnings and failures are distinct. Heatmaps show raw differences before tolerance. A report from `check` links its reference and candidate revisions. Approval requires both revisions to match the saved captures.
6. **Publication.** The runner locks the relevant destinations, stages output beside the destination and renames directories to publish a result. Approval archives the prior baseline under a sibling history directory. The two renames leave a short interruption window. If interrupted, inspect the baseline and its history before rerunning. Keep external backups of approved versions.

## Interpreting evidence

DOM range geometry is an estimate of text layout. Ink can extend outside the measured rectangles. Hit testing can miss partial occlusion. Multiple fonts may be intentional, especially for mixed scripts. Chromium provides platform font evidence for application selectors. Other engines rely on CSS and loading metadata. The diagnostic font and replacement character exercise missing-glyph signals, with additional shaping changes visible through screenshot comparison. Use a human-reviewed baseline for typography decisions.

A stable control verifies repeatability in one environment. The injected demo checks that known visible changes are detected. The separate PR comparison tests changes against the base revision. See [CI](ci.md) for the v0.1 migration exception and [security](security.md) for browser and snapshot trust boundaries.
