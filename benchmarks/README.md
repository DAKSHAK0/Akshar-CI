# Hindi checkout benchmark

The [book checkout](../examples/checkout/index.html) is a static example with no live checkout service or private customer data. It exercises the installed CLI against application markup outside the built-in demo. The [configuration](../examples/checkout/akshar.yml) selects five elements, checks their text, and loads the repository's bundled font. To try your own application, change the page path, selectors and expected text. Remove the font override to observe the application's own font selection.

## Run the example

After installing the package and Chromium, run these commands from the repository root. Choose a new reference directory on the first capture.

```sh
akshar baseline --config examples/checkout/akshar.yml --baseline out/checkout-reference
akshar check --config examples/checkout/akshar.yml --baseline out/checkout-reference --out out/healthy
akshar check --config examples/checkout/akshar.yml --baseline out/checkout-reference --out out/broken --css examples/checkout/regression.css
```

The last command should exit with status 1. Open `out/broken/report.html` to review the changed components. The [candidate stylesheet](../examples/checkout/regression.css) deliberately breaks three elements. The expected outcomes below are defined independently of the rendering engine.

| Element | 320 px | 800 px |
| --- | --- | --- |
| Heading | Overflows on one line | Healthy |
| Book | Healthy | Healthy |
| Address label | Hidden | Hidden |
| Total | Healthy | Healthy |
| Payment button | Clipped | Clipped |

## Measure repeatability and cost

Install the development extras with `python -m pip install -e '.[dev]'` and install the chosen Playwright browsers. Each invocation creates its own reference and temporary output, then emits JSON to standard output.

```sh
python benchmarks/checkout.py --browser chromium --repeats 3
python benchmarks/checkout.py --browser firefox --repeats 3
python benchmarks/checkout.py --browser webkit --repeats 3
```

Compare failure IDs and counts across engines. PNG stability is measured within each engine by hashing all ten crops for each run of a given suite. One repeat yields a null stability result. Wall times include CLI and browser startup. The sampler adds the resident memory of the CLI and descendants approximately every 50 ms. This can count shared pages more than once and miss brief peaks.

### Observed development run

Linux x86-64, Chromium 133.0.6943.0, three clean checks and three broken checks, with other tests running concurrently. Baseline capture took 2.557 s. Individual checks took 2.599–3.034 s with a maximum sampled process-tree RSS of 506.18 MiB. Both sets of crops and failure IDs repeated exactly.

| True positives | True negatives | False positives | False negatives | Precision | Recall | Accuracy |
| --- | --- | --- | --- | --- | --- | --- |
| 15 | 45 | 0 | 0 | 100% | 100% | 100% |

Both false-positive and false-negative rates were 0% on these trials. The sample contains 20 distinct comparisons repeated three times. A positive means a component was reported as a failure. Warnings are counted as negatives. These figures measure fixture-level change detection on the specific stylesheet above. Correct diagnosis of a cause, linguistic quality and accuracy on other applications require separate evaluation.

### Integrated three-engine run

See the individual [Chromium](results/chromium.json), [Firefox](results/firefox.json) and [WebKit](results/webkit.json) records for timings, memory samples and per-run fixture IDs. All three recorded 15 true positives, 45 true negatives and zero false positives or negatives per engine over three repeats. Within each engine, all clean crops, changed crops and failure IDs were stable. Shared hardware and browser versions influence timing and memory. Repeating the same application increases confidence in repeatability, not diversity of the sample.
