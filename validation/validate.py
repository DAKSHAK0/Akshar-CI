"""Opt-in smoke check. Keep raw HTML, reports and crops out of source control."""

import hashlib
import html
import json
import os
import re
import subprocess
import tempfile
from html.parser import HTMLParser
from pathlib import Path
from urllib.request import HTTPRedirectHandler, build_opener

SITES = {
    "https://www.bbc.com/hindi": ("h2", "प्रमुख समाचार"),
    "https://www.mozilla.org/hi-IN/": ("button", "मेन्यू"),
    "https://www.un.org/hi/": ("a", "एक स्वस्थ पृथ्वी"),
    "https://www.pmindia.gov.in/hi/": ("h2", "न्यूज अपडेट्स"),
    "https://hi.wordpress.org/": ("h1", "वर्डप्रेस से मिलिये"),
}
ROOT = Path(__file__).resolve().parents[1]
FONT = ROOT / "src/akshar/data/NotoSansDevanagari-Regular.ttf"


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


class Snapshot(HTMLParser):
    """Rebuild only passive markup, with a fixed policy and no remote resources."""

    tags = set(
        "header nav main section footer aside div span h1 h2 h3 h4 h5 h6 p a button "
        "ol ul li b strong i em small br article figure figcaption label style".split()
    )
    attrs = {"lang", "dir", "class", "id", "style", "hidden"}

    def __init__(self, tag, needle):
        super().__init__()
        self.tag, self.needle = tag, needle
        self.parts = [
            '<!doctype html><meta charset="utf-8">'
            '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; '
            "script-src 'unsafe-eval'; style-src 'unsafe-inline'; font-src data:; base-uri 'none'; "
            'form-action \'none\'"><body lang="hi">'
        ]
        self.active = None
        self.found = False
        self.mode = ""

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.mode = tag
        if tag not in self.tags:
            return
        if tag == self.tag:
            self.active = len(self.parts)
        clean = "".join(f' {k}="{html.escape(v or "")}"' for k, v in attrs if k in self.attrs)
        self.parts.append(f"<{tag}{clean}>")

    def handle_endtag(self, tag):
        if tag == self.tag:
            self.active = None
        if tag == self.mode:
            self.mode = ""
        if tag in self.tags:
            self.parts.append(f"</{tag}>")

    def handle_data(self, data):
        if self.mode == "script":
            return
        if self.mode == "style":
            self.parts.append(data.replace("<", r"\3c "))
            return
        if self.active is not None and not self.found and self.needle in " ".join(data.split()):
            self.parts[self.active] = self.parts[self.active][:-1] + " data-probe>"
            self.found = True
        self.parts.append(html.escape(data))


def measure(url, tag, needle, source):
    parser = Snapshot(tag, needle)
    parser.feed(source.decode("utf-8"))
    parser.close()
    if not parser.found:
        raise ValueError(f"Target changed on {url}")
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "page.html").write_text("".join(parser.parts), encoding="utf-8")
        config = {
            "base_url": "page.html",
            "baseline": "reference",
            "viewports": [320, 800],
            "components": [{"name": tag, "selector": "[data-probe]"}],
            "font": str(FONT),
        }
        (root / "config.json").write_text(json.dumps(config))
        run = subprocess.run(
            ["akshar", "scan", "--config", "config.json", "--out", "out"],
            cwd=root,
            env={**os.environ, "AKSHAR_SANDBOX": "1"},
            stdout=subprocess.DEVNULL,
            timeout=90,
            check=False,
        )
        if run.returncode not in (0, 1):
            raise RuntimeError(f"Scan failed for {url} with exit {run.returncode}")
        index = json.loads((root / "out/crops/index.json").read_text())
        report = json.loads((root / "out/report.json").read_text())
        rows = []
        for key, item in index["cases"].items():
            if item["missing"] or not re.search("[ऀ-ॿ]", item["text"]):
                raise ValueError(f"No Hindi component on {url}")
            row = {
                k: item[k]
                for k in ("width", "lines", "visible", "overflow", "vertical_overflow", "clipped")
            }
            for status in ("failures", "warnings"):
                entry = next((x for x in report[status] if x["id"] == key), None)
                if entry:
                    row.update(status=status, codes=[d["code"] for d in entry["diagnostics"]])
                    break
            else:
                if key not in report["passed"]:
                    raise ValueError("Incomplete report")
                row["status"] = "passed"
            rows.append(row)
        if sorted(r["width"] for r in rows) != [320, 800]:
            raise ValueError("Incomplete capture")
        return dict(
            url=url,
            tag=tag,
            html_sha256=hashlib.sha256(source).hexdigest(),
            chromium=index["chromium"],
            font_sha256=index["font_sha256"],
            cases=rows,
        )


def main():
    results = []
    for url, (tag, needle) in SITES.items():
        with build_opener(NoRedirect).open(url, timeout=25) as response:
            source = response.read(3_000_001)
            if len(source) > 3_000_000 or response.headers.get_content_type() != "text/html":
                raise ValueError(f"Unexpected response from {url}")
        results.append(measure(url, tag, needle, source))
    print(json.dumps({"mode": "inert-snapshots", "results": results}, indent=2))


if __name__ == "__main__":
    main()
