# Configure a project

Run `akshar init` in your project to create `akshar.config.yml`. Initialization uses exclusive creation so an existing file is safe. Commands read that file from the current working directory automatically, except for `demo`, which defaults to the bundled suite. Select another file with `--config path/to/project.yml`. Paths in YAML are relative to the configuration file. Command-line paths are relative to the working directory.

```yaml
project: hindi-checkout
base_url: http://localhost:3000
components:
  - name: checkout
    selector: "#checkout"
    route: /cart
    text: भुगतान करें
viewports: [320, 375, 768, 1440]
browser: chromium
language: hi-IN
baseline: out/baseline
output: out/check
checks:
  clipping: true
  overflow: true
  font_fallback: true
  missing_glyphs: true
```

Run `akshar doctor` to check configuration and browser startup. Start your application, run `akshar baseline` on the approved version, then `akshar check` against the updated build. Use separate reference directories for each browser. Test a proposed stylesheet with `akshar check --css candidate.css`. To apply reference styles during capture, use `akshar baseline --css approved.css`.

## Reviewing a check

For a reference in `out/baseline`, Akshar archives prior versions under `out/baseline.history`. Choose a separate output directory such as `out/review`. Using the history directory or one of its children as output exits with code 2.

When you run `akshar approve`, the browser flag takes priority over YAML. If both are absent, Akshar uses the browser stored with the captures. A mismatch exits with code 4 and leaves the reference unchanged.

After a command-line or configuration error, rerun `akshar check` before approval. Akshar marks a previous candidate stale when it can identify the output directory. If the YAML file cannot be read, only an explicit `--out` or the default `out/check` can be identified.

## Settings

| Field | Meaning |
| --- | --- |
| `project` | Optional project name |
| `base_url` | Authorized HTTP(S) URL or path to a local HTML file. Omit for generated fixtures. |
| `components` | List of unique names and CSS selectors. Names use up to 128 letters (ASCII), digits, underscores and hyphens. Each entry accepts an optional same-origin route and expected text. With a URL alone the selector defaults to `body`. |
| `browser` | `chromium` (default), `firefox`, or `webkit`. Override with `--browser`. |
| `viewports` | Unique widths from 1 to 8192 CSS pixels, default `[320, 800]` |
| `language`, `color_scheme` | Browser locale (default `hi-IN`) and `light` (default) or `dark` |
| `scale`, `text_scale` | Device scale and text size multipliers from 0.25 to 4, default 1 |
| `font`, `font_weight` | Local font file and optional integer weight from 1 to 1000 |
| `corpus` | Local TSV for generated fixtures. Incompatible with `base_url`. |
| `css` | Stylesheet file used during baseline, check and scan. A command-line stylesheet takes precedence. |
| `timeout` | Browser timeout in milliseconds from 1 to 300000, default 10000 |
| `threshold`, `max_diff_pixels` | RGB tolerance from 0 to 255 and allowed changed pixels. Both default to zero. |
| `baseline`, `output` | Separate directories, default `out/baseline` and `out/check`. Override with `--baseline` and `--out`. |
| `checks` | Boolean settings for `clipping`, `overflow`, `missing_glyphs`, `font_fallback`, `font_loading`, `overlap`, `wrapping`, `text`, `visibility`, and `visual` |

Use `akshar scan ./index.html` or `akshar scan http://localhost:3000` for a one-off inspection. A positional target overrides the configured base URL. Keep credentials out of URLs. Use only authorized pages and trusted stylesheets. Run `akshar COMMAND --help` for the flags accepted by each command.
