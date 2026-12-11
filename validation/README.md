# Hindi component smoke check

With this checkout installed, its virtual environment activated and Chromium available, run from the repository root on a host that supports Chromium sandboxing.

```sh
python validation/validate.py > /tmp/akshar-validation.json
```

This opt-in study requests one public HTML document per site over HTTPS. It sends no login credentials, follows no redirects and interacts with no controls. It selects the first matching Hindi text fragment within the specified tag (see `SITES`), marks the element and runs `akshar scan` at 320 and 800 CSS pixels. A successful script exit means the study completed. Inspect case statuses for scan failures. A changed target, unavailable site or incomplete scan stops the run. Reruns can differ as pages change.

## Observations

[Recorded measurements](results.json) include source hashes, font hash and Chromium version. Both runs yielded the same ten statuses and line counts. All targets were visible. Eight cases passed, two failed and none were warning-only.

| Public source | Target | Lines at 320 / 800 | Both widths |
|---|---|---|---|
| [BBC Hindi](https://www.bbc.com/hindi) | Main news h2 | 1 / 1 | Pass |
| [Mozilla](https://www.mozilla.org/hi-IN/) | Menu button | 1 / 1 | Pass |
| [United Nations](https://www.un.org/hi/) | Tagline link | 1 / 1 | Pass |
| [PM India](https://www.pmindia.gov.in/hi/) | News updates h2 | 1 / 1 | Pass |
| [WordPress](https://hi.wordpress.org/) | Introductory h1 | 4 / 2 | Vertical overflow |

## Interpretation

Direct Chromium navigation to Mozilla returned `ERR_EMPTY_RESPONSE`, so all five measurements used local, passive HTML reconstructions for consistency. Only selected semantic elements, layout attributes and inline CSS survive. Script elements, event handlers, linked stylesheets, remote fonts and images are omitted. The policy permits Playwright's evaluation of the font readiness check and blocks page scripts and external resources. The project supplies Noto Sans Devanagari. Temporary HTML, crops and full scan reports are discarded. No third-party assets are distributed.

The WordPress snapshot exceeded the element's client height by more than the detector's one-pixel tolerance at both widths. Neither case triggered clipping or horizontal overflow. Missing external CSS or substituted font metrics could explain this. Confidence is high in the repeated snapshot signal and low in attributing it to the live site. **No production defect was confirmed.** Check the fully styled page and actual font with a human reviewer before filing any issue. These are single-state scans without approved baselines, visual review or a linguistic assessment. The small sample cannot establish detector accuracy or site-wide coverage.
