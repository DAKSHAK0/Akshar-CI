"""Offline review pages and machine-readable test exports."""

import base64
import io
import json
import re
import xml.etree.ElementTree as ET
from html import escape
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageOps

TEMPLATES = Path(__file__).with_name("templates")


def _text(value: object) -> str:
    """Replace characters forbidden by XML 1.0 in all three exports."""
    return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]", "�", str(value))


def _html(value: object) -> str:
    return escape(_text(value))


def _load(directory: Path | None, key: str) -> Image.Image | None:
    if not directory or not key or "/" in key or "\\" in key or "\0" in key:
        return None
    path = directory / f"{key}.png"
    if path.is_symlink() or not path.is_file():
        return None
    with Image.open(path, formats=["PNG"]) as image:
        return image.convert("RGB")


def _image(label: str, image: Image.Image | None, key: str) -> str:
    if image is None:
        return f"<figure><figcaption>{label}</figcaption>Capture unavailable</figure>"
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
    return (
        f"<figure><figcaption>{label} · {image.width} × {image.height}</figcaption>"
        f'<img loading="lazy" width="{image.width}" height="{image.height}" alt="{label} for {_html(key)}" '
        f'src="data:image/png;base64,{encoded}"></figure>'
    )


def _preview(key: str, base: Path | None, candidate: Path | None) -> str:
    left = _load(base, key)
    right = _load(candidate, key)
    crops = _image("Baseline", left, key) + _image("Candidate", right, key)
    if left is None or right is None:
        return f'<div class="pair">{crops}</div>'

    # Keep crop coordinates intact. Mark the portions that exist on just one side.
    width = max(left.width, right.width)
    height = max(left.height, right.height)
    size = (width, height)
    mask = Image.new("L", size, 0)
    for crop in (left, right):
        mask.paste(255, (0, 0, *crop.size))
    overlap = (0, 0, min(left.width, right.width), min(left.height, right.height))
    channels = ImageChops.difference(left.crop(overlap), right.crop(overlap)).split()
    delta = ImageChops.lighter(channels[0], ImageChops.lighter(channels[1], channels[2]))
    mask.paste(delta, overlap)
    heat = Image.new("RGB", size, "#edf2f3")
    heat.paste(ImageOps.grayscale(right).point(lambda p: 200 + p // 5).convert("RGB"))
    tint = ImageOps.colorize(mask, "#faac5d", "#b00c37")
    heat.paste(tint, mask=mask.point(lambda value: 255 if value else 0))
    bounds = mask.getbbox()
    if bounds:
        x, y, end_x, end_y = bounds
        ImageDraw.Draw(heat).rectangle((x, y, end_x - 1, end_y - 1), outline="#63276c")

    return f"""
    <div class="viewer" style="--left:{100 * left.width / width}%;--right:{100 * right.width / width}%">
      <div class="controls interactive">
        <label>View <select class="mode">
          <option value="pair">Side by side</option><option value="split">Overlay</option>
          <option value="heat">Heatmap</option></select></label>
        <label>Zoom <select class="zoom"><option value="1">1×</option>
          <option value="2">2×</option><option value="4">4×</option></select></label>
        <label class="slider" hidden>Baseline on left
          <input type="range" min="0" max="100" value="50" aria-label="Baseline percentage">
          <output>50%</output></label>
      </div>
      <div class="scroll" tabindex="0" role="region" aria-label="Screenshots for {_html(key)}">
        <div class="images pair">{crops}{_image("Raw pixel differences", heat, key)}</div>
      </div>
      <p class="legend" hidden>Orange to red shows increasing RGB differences, including
      resized edges. The outline encloses all changes before tolerance.</p>
    </div>"""


def _diagnostics(row: dict) -> list[dict]:
    return row.get("diagnostics") or [
        {"code": "AKSHAR-DIFF", "message": row.get("feature") or "Rendering change"}
    ]


def _finding(row: dict, status: str, base: Path | None, candidate: Path | None) -> str:
    key = row["id"]
    component = _html(row.get("component", ""))
    width = _html(row.get("width", ""))
    browser = _html(row.get("browser", ""))
    selector = _html(row.get("selector") or "")
    parts = [
        (
            f'<article data-status="{status}" data-component="{component}" '
            f'data-width="{width}" data-browser="{browser}">'
        ),
        f'<header><b class="{status}">{status}</b><h2>{_html(key)}</h2></header>',
        f'<p class="sample" dir="auto">{_html(row.get("text", ""))}</p>',
        f"<p>{component} · {width} px · {_html(row.get('changed_pixels', 0))} changed pixels</p>",
    ]
    if selector:
        parts.append(
            f'<code>{selector}</code> <button class="copy interactive">Copy selector</button>'
        )
    for diag in _diagnostics(row):
        parts.append(f"<h3>{_html(diag['code'])} · {_html(diag['message'])}</h3>")
        for name in ("severity", "confidence", "evidence", "suggestion"):
            if diag.get(name) is not None:
                parts.append(f"<p><strong>{name.title()}</strong> {_html(diag[name])}</p>")
    parts.append(_preview(key, base, candidate))
    metrics = {name: row.get(name) for name in ("before", "after", "bounds", "feature")}
    details = _html(json.dumps(metrics, ensure_ascii=False, indent=2))
    parts.append(
        f"<details><summary>Measurements</summary><pre>{details}</pre></details></article>"
    )
    return "".join(parts)


def _filter(label: str, name: str, values: set[str]) -> str:
    options = "".join(f"<option>{_html(value)}</option>" for value in sorted(values) if value)
    if not options:
        return ""
    return f'<label>{label}<select data-field="{name}"><option value="">All</option>{options}</select></label>'


def _page(result: dict, base: Path | None, candidate: Path | None) -> str:
    env = result.get("environment", {})
    meta = {k: v for k, v in result.items() if k not in ("passed", "failures", "warnings", "error")}
    browser = env.get("browser") or result.get("chromium", "")
    findings = [("failure", row) for row in result.get("failures", [])]
    findings.extend(("warning", row) for row in result.get("warnings", []))
    filters = ""
    if findings:
        filters = '<div class="controls interactive"><label>Search findings<input type="search" id="query"></label>'
        filters += _filter("Status", "status", {status for status, _ in findings})
        for field in ("component", "width", "browser"):
            filters += _filter(
                field.title(), field, {str(row.get(field, "")) for _, row in findings}
            )
        filters += '<output id="count" aria-live="polite"></output></div>'
    error = f'<p role="alert">{_html(result["error"])}</p>' if result.get("error") else ""
    cards = "".join(_finding(row, status, base, candidate) for status, row in findings)
    passed = result.get("passed", [])
    inventory = ""
    if passed:
        cases = "".join(f"<li>{_html(key)}</li>" for key in passed)
        inventory = f"<details><summary>Passing fixtures</summary><ul>{cases}</ul></details>"
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data:">
<title>Akshar CI · Rendering report</title>
<style>{(TEMPLATES / "report.css").read_text(encoding="utf-8")}</style></head>
<body><main>
<header><h1>Akshar CI</h1><span>{_html(browser)}</span></header>
<div class="counts"><b>{_html(result.get("total", 0))} fixtures</b>
<b class="passed">{len(passed)} passed</b>
<b class="failure">{len(result.get("failures", []))} failed</b>
<b class="warning">{len(result.get("warnings", []))} warnings</b></div>
{error}<details><summary>Run details</summary>
<pre>{_html(json.dumps(meta, indent=2, ensure_ascii=False))}</pre></details>
{filters}{cards}{inventory}</main>
<script>{(TEMPLATES / "report.js").read_text(encoding="utf-8")}</script></body></html>"""


def write_reports(result: dict, output: Path, base: Path | None, candidate: Path | None) -> None:
    """Write the three presentation formats alongside the canonical JSON report."""
    output.mkdir(parents=True, exist_ok=True)
    (output / "report.html").write_text(_page(result, base, candidate), encoding="utf-8")

    suite = ET.Element("testsuite", name="Akshar CI")
    for key in result.get("passed", []):
        ET.SubElement(suite, "testcase", name=_text(key))
    sarif_results = []
    for group, level in (("failures", "error"), ("warnings", "warning")):
        for row in result.get(group, []):
            key = _text(row["id"])
            case = ET.SubElement(suite, "testcase", name=key)
            messages = []
            for diagnostic in _diagnostics(row):
                message = _text(diagnostic["message"])
                code = _text(diagnostic["code"])
                messages.append(f"{code} {message}")
                sarif_results.append(
                    {
                        "ruleId": code,
                        "level": diagnostic.get("severity", level),
                        "message": {"text": f"{key} · {message}"},
                        "locations": [{"logicalLocations": [{"name": key}]}],
                    }
                )
            tag = "failure" if group == "failures" else "system-out"
            ET.SubElement(case, tag).text = "\n".join(messages)
    run = {"tool": {"driver": {"name": "Akshar CI"}}, "results": sarif_results}
    if result.get("error"):
        message = _text(result["error"])
        case = ET.SubElement(suite, "testcase", name="Capture")
        ET.SubElement(case, "error").text = message
        run["invocations"] = [
            {
                "executionSuccessful": False,
                "toolExecutionNotifications": [{"level": "error", "message": {"text": message}}],
            }
        ]
    suite.set("tests", str(len(suite)))
    suite.set("failures", str(len(result.get("failures", []))))
    suite.set("errors", str(int(bool(result.get("error")))))
    ET.ElementTree(suite).write(output / "report.xml", encoding="utf-8", xml_declaration=True)
    sarif = {"version": "2.1.0", "runs": [run]}
    (output / "report.sarif").write_text(json.dumps(sarif, indent=2), encoding="utf-8")
