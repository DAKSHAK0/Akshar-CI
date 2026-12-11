# Hindi rendering corpus

[The extended inventory](hindi.tsv) has 170 original Hindi UI examples (165 distinct after NFC normalization). Three fixture types at 320 and 800 CSS pixels give 1,020 cases for one browser and font. The 25-string release demo remains a separate smoke test.

## Run the extended suite

Install Akshar CI and Chromium as described in the project README. In the checkout root, save this as `hindi.yml` and use a fresh reference path. Paths in the YAML are relative to its location.

```yaml
corpus: corpus/hindi.tsv
viewports: [320, 800]
baseline: out/hindi-reference
output: out/hindi-review
```

```sh
akshar baseline --config hindi.yml
akshar check --config hindi.yml
```

Review the reference images before relying on them. A repeat render can reproduce a pre-existing defect. The inventory checks run with `python -m pytest tests/test_corpus.py`.

## Try a second font

The default font is Noto Sans Devanagari. To compare with Noto Serif Devanagari Regular on Debian 13, install the [Debian fonts-noto-core package](https://packages.debian.org/trixie/fonts-noto-core) and check the font bytes.

```sh
sudo apt-get install fonts-noto-core=20201225-2
echo '662c3cd6e17dd0561f53fe28ce6c32d7d64e650119f4bb0428fc50206bbc46fe  /usr/share/fonts/truetype/noto/NotoSerifDevanagari-Regular.ttf' | sha256sum -c -
```

In a copy of the YAML called `serif.yml`, set `font: /usr/share/fonts/truetype/noto/NotoSerifDevanagari-Regular.ttf` and choose separate baseline and output directories. Run both commands with `--config serif.yml`. Keep browser, OS and installed fallback fonts consistent within each comparison. These Noto fonts cover every Devanagari code point in the inventory. Latin letters, @ and ° exercise system fallback.

Noto Serif Devanagari Regular 2.001 is copyright 2019 Google Inc., distributed under the SIL Open Font License 1.1. The package includes the license in `/usr/share/doc/fonts-noto-core/copyright`.

## Reading the cases

Each UTF-8 line contains literal text, a tab, and a short annotation describing what to inspect. The sequence `\n` represents an explicit line break. Preserve formatting characters and original Unicode sequences when editing.

- Vowels and marks exercise pre-base signs, lower and upper ink, nasalization, visarga and nukta.
- Conjunct, reph, rakar and half-form cases target cluster shaping. In the original 25 cases, read row 2's प्र as rakar and row 8's स्थि as स् + थ + ि. Use कार्य पूरा करें here for reph.
- Five pairs compare a precomposed nukta letter with its canonical decomposition. For example, U+095E and U+092B U+093C both normalize to the latter under NFC. Keep the original bytes for comparison.
- Three triads place U+200D (ZWJ), U+200C (ZWNJ) or no control after a virama. Compare forms within a font. The rendered glyphs can differ by design.
- Mixed scripts, punctuation and numbers include email addresses, currency, percentages and dates. Break tests use U+00A0 (no-break space), U+200B (zero-width space), explicit breaks and longer form prompts.

These are engineering probes, with no native-speaker or typography-expert sign-off. The annotations identify review targets and do not define a single correct visual result. The examples draw on [W3C Devanagari Layout Requirements](https://www.w3.org/International/ilreq/devanagari/), [Unicode chapter 12](https://www.unicode.org/versions/Unicode16.0.0/core-spec/chapter-12/) and [Unicode normalization forms](https://www.unicode.org/reports/tr15/).
