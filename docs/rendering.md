# Reading capture evidence

The generated fixtures use a minimum row height and grow with their content. Each application component instead gets a Playwright element screenshot. Missing or collapsed elements have a one-pixel placeholder and explicit status in the capture manifest. For dynamically loaded UIs, use an unambiguous CSS selector that attaches when the component is ready. A present loading skeleton can otherwise be captured. Use deterministic test data and avoid sensitive pages because text and pixel data are recorded.

The harness permits same-origin resources and restricts local routes to the page’s directory tree. External font or script hosts may be blocked. Bundle required assets locally. Request filtering is a reproducibility measure. Run only authorized test pages in an isolated environment.

## What the measurements mean

- **Visibility** checks non-empty text, layout, transparent styles and hidden ancestors. Full occlusion can evade those checks. Overlap samples visible line rectangle centers in the application viewport. A translucent overlay can trigger a warning.
- **Overflow** compares scroll and client dimensions with a one-pixel tolerance. Clipping signals include an active clip path or a text range that exceeds a clipping box. DOM ranges describe layout bounds, and a matra's ink can extend beyond those bounds.
- **Font loading** records errored faces in the selected CSS family. On Chromium, application captures query the browser's platform font list for the selected node. Mixed scripts can legitimately use multiple fonts. An empty list means no platform evidence was available.
- **Glyph evidence** includes replacement characters, the diagnostic font’s deliberate missing outline and characters whose isolated canvas raster matches a nonblank U+10FFFF reference. The probe uses a 32 px font and samples the first 512 UTF-16 units, skipping marks and format controls during raster comparison. Font fallback, blank reference images, context-sensitive shaping and fonts with code-point-specific boxes can hide failures. Matching outlines are a review cue.
- **Advances** record up to 128 grapheme range widths per component in CSS pixels using the browser's segmenter. Each text node is segmented separately. Ligatures, tracking, wrapping and font changes can alter these values. Combining marks may move while a cluster retains the same advance. Use the visual diff to inspect ink placement and consult a reader of the language for linguistic correctness.
