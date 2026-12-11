# Indic fixture packs

Use these packs in a source checkout. Each prompt runs as a button, label and heading at 320 and 800 CSS pixels. Each configuration selects its own locale, corpus, font and reference directory. The original 25-prompt demo stays separate.

| Config | Inventory | What to inspect | Cases |
| --- | --- | --- | ---: |
| [hi-IN](../corpus/hi.yml) | [Hindi](../corpus/hindi.tsv) | nukta pairs, join controls, reph and line breaks | 1,020 |
| [bn-IN](../corpus/bn.yml) | [Bengali](../corpus/bengali.tsv) | two-part ো and ৌ, ক্ষ and chandrabindu | 96 |
| [gu-IN](../corpus/gu.yml) | [Gujarati](../corpus/gujarati.tsv) | જ્ઞ, reph, vocalic ૃ and nasalization | 96 |
| [ta-IN](../corpus/ta.yml) | [Tamil](../corpus/tamil.tsv) | pulli, two-part ொ and ோ, retroflex doubling | 96 |
| [te-IN](../corpus/te.yml) | [Telugu](../corpus/telugu.tsv) | క్ష్య, subjoined consonants and a non-joiner | 96 |

[Unicode chapter 12](https://www.unicode.org/versions/Unicode16.0.0/core-spec/chapter-12/) describes the script behavior behind these probes. Each new pack contains 16 original prompts including local digits, a narrow-width challenge and an explicit break. **Human review is pending for every pack.** A repeated capture can reproduce an incorrect reference. Script-specific accuracy of the clipping, wrapping and missing-glyph detectors remains unmeasured for the four new packs.

## Reproduce a comparison

Install Akshar CI and Chromium per the [README](../README.md). The four additional fonts come from Debian's fonts-noto-core package. On other systems change the font paths in the YAML files. Paths are relative to the configuration file. Keep font bytes, browser and installed fallback fonts stable across runs.

```sh
sudo apt-get install fonts-noto-core
python -m pip install fonttools==4.61.1
set -e
for code in bn gu ta te; do
  config="corpus/$code.yml"
  python corpus/audit.py coverage "corpus/$(awk '/^corpus:/ {print $2}' "$config")" "$(awk '/^font:/ {print $2}' "$config")"
  akshar baseline --config "$config"
  akshar check --config "$config"
done
```

Create each baseline once. On subsequent runs use only the check command, for example `akshar check --config corpus/ta.yml --css candidate.css`. Open `out/ta-check/report.html` or parse the adjacent `report.json`. Inspect the PNGs under `out/ta-ref` before treating them as approved references.

FontTools is optional and used by the coverage subcommand. It checks the font's Unicode character map for each distinct character in column one, including spaces and join controls, excluding encoded line breaks. An unmapped code point or glyph ID zero returns exit code 1. Default-ignorable controls may work even if unmapped. This check cannot establish contextual shaping, actual browser font selection or visual correctness. Hindi intentionally exercises system fallback in mixed-script cases.

Local smoke test with Chromium 133.0.6943.0 and fonts-noto-core 20201225-2 produced 384 repeat comparisons across the four new packs with zero failures and warnings. All 39 Bengali, 42 Gujarati, 33 Tamil and 43 Telugu distinct characters mapped in the corresponding fonts. As a negative control the Tamil font lacked 38 of the 39 Bengali pack characters.

The additional Noto Sans Regular fonts remain system dependencies under the SIL Open Font License 1.1. Bengali and Tamil are copyright 2017 Google Inc., Gujarati 2019 Google Inc. and Telugu 2019 Google LLC. See `/usr/share/doc/fonts-noto-core/copyright` for terms. The reference index records each font's SHA-256.

## Independent Hindi review

### Offline review desk

Build a standalone HTML file with Python from the source checkout. Use a fresh output path.

```sh
python corpus/audit.py desk out/hi-ref/index.json review.html
```

The builder checks each PNG against the supplied index and embeds the images and expected text. Use a trusted reference and keep the file private if its content is sensitive. Give each reviewer a separate copy of the blank desk. Open it locally in Chromium, enter a pseudonym and choose a role before recording a decision. Review the image at actual size, then zoom to inspect marks. Use **Next** to skip an unseen case. Verdict changes are recorded on navigation, draft save or export. A concern requires a severity, observation and proposed change.

**Save draft** downloads JSON to resume in the same desk. It preserves unfinished edits separately from recorded decisions. Check that the file downloaded before you close the tab. The browser may still show a warning because the desk cannot verify the download. **Resume draft** checks the reference digest and restores the review. Complete or clear unfinished decisions before exporting. **Export TSV** writes all rows, including pending ones, in the worksheet format below. Drafts contain reviewer notes. Keep them separate and private. Exporting a file does not constitute approval.

### Plain worksheets

Generate two separate UTF-8 TSV sheets from a fresh fixture reference. Use the same index and PNGs for both reviewers.

```sh
akshar baseline --config corpus/hi.yml
python corpus/audit.py sheet out/hi-ref/index.json > out/reader.tsv
cp out/reader.tsv out/typographer.tsv
```

Each sheet has 1,020 rows with the index digest, PNG filename, expected text, exact Unicode sequence, inspection focus and review fields. Import columns as plain text. A literal `\n` denotes a forced break. Example of an unreviewed row with selected columns shown below.

| Image | Expected | Focus | Verdict |
| --- | --- | --- | --- |
| 320-button-9a1a23b6d9530afe.png | अगला पृष्ठ खोलें | independent अ and vocalic ऋ sign | pending |

1. Assign one native Hindi reader and one independent Devanagari typographer. Neither should have authored the prompts or seen the other's decisions. Keep identifying details private. Use reviewer IDs, role and UTC date.
2. Open each PNG at actual size before zooming. The reader checks meaning, natural UI phrasing, spelling, readability and breaks. The typographer checks marks, conjuncts, join controls, clipping and spacing against the code points and font design. Distinguish valid stylistic variants from missing ink.
3. Enter `accept`, `revise` or `uncertain` per row. For concerns record severity (minor, major or blocking), observed location and proposed change. Preserve intentional stress cases and flag them explicitly. Leave unseen rows pending.
4. Match sheets by index digest and image. Report counts by reviewer, unresolved rows and disagreements. Have an independent specialist adjudicate disputed cases. Re-render changed cases and obtain fresh decisions before sign-off. Keep both original sheets with the baseline. Claim review only for the exact snapshots approved by both roles.
