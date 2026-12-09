"""Component-level screenshot comparisons for the Hindi fixture corpus."""
import argparse
import base64
import hashlib
import html
import io
import json
import os
from pathlib import Path
import sys

from PIL import Image, ImageChops
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent
ROWS = [line.split("\t") for line in (ROOT / "corpus.tsv").read_text().splitlines()]
COMPONENTS = {"button": "button", "label": "label", "heading": "h2"}
WIDTHS = (320, 800)
TARGETS = {"clip": ("button", 1), "glyph": ("label", 16), "wrap": ("heading", 24)}
STYLE = """
* {box-sizing:border-box}
body {margin:0;background:white;color:#192838}
article {height:164px;padding:8px;overflow:hidden}
.component {display:block;width:min(100%,620px);margin:0;border:0;padding:10px 14px;
 text-align:left;font:24px/1.5 Main,sans-serif;white-space:pre-line;background:#fff}
button.component {background:#e9f2ff;border-radius:6px}
h2.component {font-size:30px}
span {display:block}
input {display:block;margin-left:14px;width:65%;height:18px;border:1px solid #b7c2cc}
"""
FAULT_CSS = """
#button-01 span {clip-path:inset(12px 0 0)}
#label-16 {font-family:Diagnostic,sans-serif}
@media (max-width:400px) {#heading-24 {white-space:nowrap;overflow:hidden}}
"""


def font_uri(name):
    data = (ROOT / "fonts" / name).read_bytes()
    return "url(data:font/ttf;base64," + base64.b64encode(data).decode() + ")"


def document(kind, css):
    faces = "".join("@font-face{font-family:" + family + ";src:" + font_uri(file) + "}"
                    for family, file in [("Main", "NotoSansDevanagari-Regular.ttf"),
                                         ("Diagnostic", "AksharDiagnostic.ttf")])
    parts = ["<!doctype html><html lang=hi><meta charset=utf-8><style>",
             faces, STYLE, css, "</style><body>"]
    tag = COMPONENTS[kind]
    for n, (value, _) in enumerate(ROWS, 1):
        value = html.escape(value.replace("\\n", "\n"))
        association = f' for="field-{n}"' if kind == "label" else ""
        field = f'<input id="field-{n}">' if kind == "label" else ""
        parts.append(f'<article><{tag} class="component" id="{kind}-{n:02}"{association}>'
                     f'<span>{value}</span></{tag}>{field}</article>')
    return "".join(parts) + "</body></html>"


def capture(browser, directory, css):
    directory.mkdir(parents=True, exist_ok=True)
    metrics = {}
    for width in WIDTHS:
        page = browser.new_page(viewport={"width": width, "height": 720},
                                device_scale_factor=1, locale="hi-IN")
        for kind in COMPONENTS:
            page.set_content(document(kind, css))
            page.evaluate("document.fonts.ready")
            boxes = page.locator(".component").evaluate_all("""els => els.map(el => {
              const span = el.querySelector('span'), range = document.createRange();
              range.selectNodeContents(span);
              const rects = [...range.getClientRects()];
              return {lines:new Set(rects.map(r => r.top)).size,
                      overflow:el.scrollWidth > el.clientWidth,
                      font:getComputedStyle(el).fontFamily,
                      box:el.parentNode.getBoundingClientRect().toJSON()};
            })""")
            sheet = Image.open(io.BytesIO(page.screenshot(full_page=True))).convert("RGB")
            for n, item in enumerate(boxes, 1):
                key = f"{width}-{kind}-{n:02}"
                box = item.pop("box")
                sheet.crop(tuple(round(box[k]) for k in ("left","top","right","bottom"))
                           ).save(directory / f"{key}.png")
                metrics[key] = item
        page.close()
    metadata = {"chromium": browser.version, "corpus_sha256":
                hashlib.sha256((ROOT / "corpus.tsv").read_bytes()).hexdigest(), "cases": metrics}
    (directory / "index.json").write_text(json.dumps(metadata, indent=2))


def embedded(path):
    return "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode()


def compare(base, candidate, output):
    old, new = [json.loads((d / "index.json").read_text()) for d in (base, candidate)]
    for field in ("chromium", "corpus_sha256"):
        if old[field] != new[field]:
            raise ValueError(f"Incompatible baseline: {field}")
    if old["cases"].keys() != new["cases"].keys():
        raise ValueError("Fixture inventory differs")
    findings, cards = [], []
    for key, before in old["cases"].items():
        after = new["cases"][key]
        paths = [d / (key + ".png") for d in (base, candidate)]
        a, b = [Image.open(p).convert("RGB") for p in paths]
        if a.size != b.size:
            raise ValueError(f"Crop size differs for {key}")
        diff = ImageChops.difference(a, b)
        bounds = diff.getbbox()
        if bounds is None and before == after:
            continue
        changed = sum(p != (0,0,0) for p in diff.get_flattened_data())
        width, kind, idx = key.split("-")
        value, feature = ROWS[int(idx)-1]
        findings.append(dict(id=key, text=value, feature=feature, changed_pixels=changed,
                             bounds=bounds, before=before, after=after))
        cards.append(f'<section><h2>{kind} {idx} · {width}px</h2><p lang=hi>{html.escape(value)}</p>'
                     f'<p>{feature} · {changed} changed pixels · lines {before["lines"]} → {after["lines"]}'
                     f' · overflow {before["overflow"]} → {after["overflow"]}</p><div>' +
                     "".join(f'<figure><figcaption>{label}</figcaption><img src="{embedded(path)}" '
                             f'alt="{label} {key}"></figure>' for label, path in zip(("Baseline","Candidate"),paths)) +
                     "</div></section>")
    total = len(new["cases"])
    output.mkdir(parents=True, exist_ok=True)
    (output / "report.json").write_text(json.dumps(dict(chromium=new["chromium"], total=total,
                                           failures=findings), ensure_ascii=False, indent=2))
    title = f'Akshar CI · {len(findings)} changed / {total} fixtures'
    (output / "report.html").write_text('<!doctype html><meta charset=utf-8><meta name=viewport '
        'content="width=device-width,initial-scale=1"><title>'+title+'</title><style>'
        'body{font:16px/1.5 system-ui;margin:auto;padding:24px;max-width:1200px;color:#192838}'
        'section{border-top:1px solid #acb9c5}div{display:flex;gap:12px}figure{margin:0;min-width:0}'
        'img{max-width:100%;border:1px solid #ddd}figcaption{font-weight:bold}</style>'
        f'<h1>{title}</h1><p>Chromium {new["chromium"]} · 25 strings × 3 components × 2 widths</p>'
        + "".join(cards))
    print(f"{len(findings)} changed / {total} fixtures · {output}")
    return {f["id"] for f in findings}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("baseline","check","demo"))
    parser.add_argument("--baseline", type=Path, default=Path("out/baseline"))
    parser.add_argument("--out", type=Path, default=Path("out/check"))
    parser.add_argument("--css", type=Path, help="Candidate stylesheet applied after fixture styles")
    parser.add_argument("--inject", action="store_true", help="Apply the demonstration defects")
    args = parser.parse_args()
    if args.action == "baseline" and args.baseline.exists():
        parser.error("Select a fresh baseline directory")
    if args.action == "check" and (args.out / "crops").resolve() == args.baseline.resolve():
        parser.error("Candidate crops must have a different directory from the baseline")
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get("AKSHAR_CHROME"),
                                     args=["--disable-gpu","--disable-dev-shm-usage","--no-sandbox"])
        if args.action == "baseline":
            capture(browser, args.baseline, "")
            return 0
        if args.action == "demo":
            base = args.out / "reference"
            capture(browser, base, "")
            for name, css in [("control",""),("injected",FAULT_CSS)]:
                dest = args.out / name
                capture(browser, dest / "crops", css)
                observed = compare(base, dest / "crops", dest)
                expected = {f"{w}-{kind}-{n:02}" for w in WIDTHS for fault,(kind,n)
                            in TARGETS.items() if fault != "wrap" or w == 320} if css else set()
                if css:
                    results = json.loads((dest / "report.json").read_text())["failures"]
                    assert all(row["changed_pixels"] > 0 for row in results), "Expected visible changes"
                    wrap = next(row for row in results if row["id"] == "320-heading-24")
                    assert wrap["after"]["overflow"] and wrap["before"]["lines"] > wrap["after"]["lines"]
                if observed != expected:
                    raise AssertionError(f"{name}: expected {expected}, observed {observed}")
            return 0
        css = args.css.read_text() if args.css else ""
        capture(browser, args.out / "crops", css + (FAULT_CSS if args.inject else ""))
        return int(bool(compare(args.baseline, args.out / "crops", args.out)))


if __name__ == "__main__":
    sys.exit(main())
