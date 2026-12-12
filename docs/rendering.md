# Reading capture evidence

The generated fixtures use a minimum row height and grow with their content. Each application component instead gets a Playwright element screenshot. Missing or collapsed elements have a one-pixel placeholder and explicit status in the capture manifest. For dynamically loaded UIs, use an unambiguous CSS selector that attaches when the component is ready. A present loading skeleton can otherwise be captured. Use deterministic test data and avoid sensitive pages because text and pixel data are recorded.

The harness permits same-origin resources and restricts local routes to the page’s directory tree. External font or script hosts may be blocked. Bundle required assets locally. Request filtering is a reproducibility measure. Run only authorized test pages in an isolated environment.

## What the measurements mean

- **Visibility** checks each text fragment for layout, visible text fill and hidden ancestors up to the document root. A component counts as visible if any nonblank text is visible. Partial loss, full occlusion, background-clipped text and text shadows can fool these checks. Overlap samples visible line rectangle centers in the application viewport. A translucent overlay can trigger a warning.
- **Line count** uses text rectangles, ignoring duplicate boxes from nested elements. Mixed sizes with substantial vertical overlap count as one line. Very tight spacing, vertical writing, rotated text and empty lines can skew this estimate.
- **Overflow** compares scroll and client dimensions with a one-pixel tolerance. Clipping signals include an active clip path or a text range that exceeds a clipping box. DOM ranges describe layout bounds, and a matra's ink can extend beyond those bounds.
- **Font loading** records errored faces in the selected CSS family. On Chromium, application captures query the browser's platform font list for the selected node. Mixed scripts can legitimately use multiple fonts. An empty list means no platform evidence was available.
- **Glyph evidence** includes replacement characters, matches to glyph zero in local fonts and characters whose isolated canvas raster matches a nonblank U+10FFFF reference. The probe uses a 32 px font and samples the first 512 UTF-16 units, skipping marks and format controls during raster comparison. Font fallback, blank reference images, context-sensitive shaping and fonts with code-point-specific boxes can hide failures. Matching outlines are a review cue.
- **Advances** record up to 128 grapheme range widths per component in CSS pixels using the browser's segmenter. Each text node is segmented separately. Ligatures, tracking, wrapping and font changes can alter these values. Combining marks may move while a cluster retains the same advance. Use the visual diff to inspect ink placement and consult a reader of the language for linguistic correctness.

## Diagnosing missing shapes and displaced marks

For a local font injected by Akshar, a single loaded face in the first CSS family enables an additional check. FontTools compares explicit Unicode mappings with that font's nonempty glyph-zero outline. Exact duplicates appear in `notdef_matches` and `glyph_evidence`. Absence from the mapping alone is inconclusive because the browser can choose a fallback. The probe skips virama clusters to avoid accusing a component letter that shapes into a valid conjunct. It uses the first 128 segmented clusters, or a 512-character text sample when no ranges are available. Unsupported outlines, nonidentical boxes, ligatures and nested styles can defeat this heuristic. Only use trusted font inputs.

For unchanged text, font size, segmentation and advances, the comparator checks the isolated clusters' rounded canvas ink bounds (left, right, ascent, descent at 32 CSS px). It reports up to five changes with one-based indices in a `position` warning. Missing-glyph evidence takes precedence. Old captures lacking `cluster_ink` skip this extra comparison. Canvas uses the target's family, weight and style. It cannot recover contextual shaping, every CSS font feature or a movement entirely inside unchanged bounds. Inspect the actual screenshot before attributing a change to a mark.

### Controlled experiment

Run `pytest tests/test_render.py -k independent_glyph_mutations` with `AKSHAR_TEST_BROWSER` set to chromium, firefox or webkit. The test makes a temporary copy of the bundled font, replaces क with glyph zero and raises the anusvara in यं by 300 font units. It retains क्षि and य as controls. At 320 px, each string appears in three component types across three browsers.

| Targeted diagnostic | Previous detector (94b54ea) | Current |
| --- | ---: | ---: |
| Missing outline on क | 0/9 | 9/9 |
| Equal-width movement on यं | 0/9 | 9/9 |
| False alarms on unchanged क्षि and य in the modified font | 0/18 | 0/18 |

All 36 original-font cases were free of missing-glyph warnings. These counts measure diagnostic attribution on synthetic mutations. The existing pixel diff can already catch changed crops. The repeated cases share one font and two mutations, so the counts do not estimate accuracy on arbitrary sites.
