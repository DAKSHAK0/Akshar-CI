"""Measure rendered text and capture aligned fixture or application screenshots."""

from __future__ import annotations

import base64
import hashlib
import html
import io
import json
import re
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit

from PIL import Image
from playwright.sync_api import Browser, CDPSession, Page, Route
from playwright.sync_api import TimeoutError as PlaywrightTimeout

from .glyphs import inspect_outlines

DATA = Path(__file__).with_name("data")
TAGS = {"button": "button", "heading": "h2", "label": "label"}
STYLE = """
* {box-sizing:border-box}
body {margin:0;background:white;color:#192838}
article {min-height:164px;padding:8px}
.component {display:block;width:min(100%,620px);margin:0;border:0;padding:10px 14px;
 text-align:left;font:24px/1.5 Main,sans-serif;white-space:pre-line;background:#fff}
button.component {background:#e9f2ff;border-radius:6px}
h2.component {font-size:30px}
span {display:block}
input {display:block;margin-left:14px;width:65%;height:18px;border:1px solid #b7c2cc}
@media (prefers-color-scheme:dark) {
  body,.component {color:#fff;background:#172535}
  button.component {background:#254660}
}
"""
FAULT_CSS = """
#button-01 span {clip-path:inset(12px 0 0)}
#label-16 {font-family:Diagnostic,sans-serif}
@media (max-width:400px) {#heading-24 {white-space:nowrap;overflow:hidden}}
"""
FREEZE = """
*,*::before,*::after {animation:none!important;transition:none!important;
  caret-color:transparent!important;scroll-behavior:auto!important}
"""

# A range measures layout, not glyph ink. Treat intersections as clipping hints.
MEASURE = r"""
(el, fixture) => {
  const target = fixture ? el.querySelector('span') : el;
  const style = getComputedStyle(target);
  const range = document.createRange();
  range.selectNodeContents(target);
  const rects = [...range.getClientRects()].filter(r => r.width && r.height);
  const bounds = range.getBoundingClientRect();
  if (target.matches('input[type="password"]')) throw new Error('Password fields are unsupported');
  const text = target.matches('input,textarea')
    ? target.value || target.placeholder : target.textContent;
  const box = (fixture ? el.parentElement : el).getBoundingClientRect();
  // CSS can retain the RGB components at zero alpha. Modern colors use a slash.
  const transparent = /^(?:rgba|hsla)\([^)]*,\s*0(?:\.0+)?%?\s*\)$|\/\s*0(?:\.0+)?%?\s*\)$/i;
  function painted(node) {
    const ink = getComputedStyle(node);
    if (ink.visibility !== 'visible' || parseFloat(ink.fontSize) === 0 ||
        transparent.test(ink.webkitTextFillColor || ink.color)) return false;
    // A descendant can override inherited text color but not ancestor opacity.
    for (let n = node; n; n = n.parentElement) {
      const css = getComputedStyle(n);
      if (css.display === 'none' || css.opacity === '0' || css.contentVisibility === 'hidden')
        return false;
    }
    return true;
  }
  // Use text fragments only. A range over the whole component also includes
  // element boxes, which can span several lines or duplicate child rectangles.
  const fragments = [];
  const walker = document.createTreeWalker(target, NodeFilter.SHOW_TEXT);
  let visible = false;
  if (target.matches('input,textarea')) {
    visible = Boolean(text.trim() && target.getClientRects().length && painted(target));
  } else {
    while (walker.nextNode()) {
      const leaf = walker.currentNode;
      if (!leaf.data.trim()) continue;
      range.selectNodeContents(leaf);
      const runs = [...range.getClientRects()].filter(r => r.width && r.height);
      if (runs.length && !visible) visible = painted(leaf.parentElement);
      fragments.push(...runs);
    }
  }
  // Mixed inline sizes on a shared baseline can have different rectangle tops.
  // Anchor each row to its first fragment to avoid chaining adjacent lines.
  let lines = 0, anchor;
  for (const r of fragments.sort((a, b) => a.top - b.top)) {
    if (anchor) {
      const overlap = Math.min(anchor.bottom, r.bottom) - r.top;
      // Equal-size lines can overlap when the line height is unusually tight.
      if (Math.round(anchor.top) === Math.round(r.top) ||
          (Math.abs(anchor.height - r.height) >= 1 &&
           overlap >= Math.min(anchor.height, r.height) / 2)) continue;
    }
    lines++;
    anchor = r;
  }
  let clipped = false, overflow = false, vertical = false;
  for (let node = target; node && node !== document.documentElement; node = node.parentElement) {
    const css = getComputedStyle(node);
    const rect = node.getBoundingClientRect();
    if ((node === el || node === target) && css.display !== 'inline') {
      // Inline elements can have zero client dimensions despite visible text.

      overflow ||= node.scrollWidth > node.clientWidth + 1;
      vertical ||= node.scrollHeight > node.clientHeight + 1;
    }
    const cuts = axis => ['clip','hidden'].includes(axis);
    const cutX = cuts(css.overflowX), cutY = cuts(css.overflowY);
    if (rects.length) {
      if (cutX && (bounds.right <= rect.left || bounds.left >= rect.right)) visible = false;
      if (cutY && (bounds.bottom <= rect.top || bounds.top >= rect.bottom)) visible = false;
      clipped ||= (cutX && (bounds.left < rect.left-1 || bounds.right > rect.right+1))
               || (cutY && (bounds.top < rect.top-1 || bounds.bottom > rect.bottom+1));
    }
    clipped ||= css.clipPath !== 'none';
    if (fixture && node === el.parentElement) break;
  }
  let overlap = false;
  if (!fixture && visible && style.pointerEvents !== 'none') {
    for (const r of rects.slice(0, 100)) {
      const top = document.elementFromPoint(r.left + r.width/2, r.top + r.height/2);
      if (top && !el.contains(top) && !top.contains(el)) { overlap = true; break; }
    }
  }
  const family = style.fontFamily.split(',')[0].trim().replace(/['"]/g,'');
  const faces = [...document.fonts].filter(f => f.family.replace(/['"]/g,'') === family);
  // Preserve cluster advances, including the effect of ligatures and tracking.
  const advances = [], clusters = [];
  if (typeof Intl.Segmenter === 'function') {
    const segments = new Intl.Segmenter(undefined, {granularity:'grapheme'});
    walker.currentNode = target;
    while (advances.length < 128 && walker.nextNode()) {
      const node = walker.currentNode;
      for (const {segment, index} of segments.segment(node.data)) {
        clusters.push(segment);
        range.setStart(node,index);
        range.setEnd(node,index + segment.length);
        advances.push(Math.round(range.getBoundingClientRect().width * 64) / 64);
        if (advances.length === 128) break;
      }
    }
  }
  // Compare isolated glyphs to the browser's rendering of a Unicode noncharacter.
  // Ignore blank references. OS fallback may replace unsupported glyphs entirely.
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = 64;
  const ctx = canvas.getContext('2d', {willReadFrequently:true});
  ctx.font = style.fontStyle + ' ' + style.fontWeight + ' 32px ' + style.fontFamily;
  // Ink bounds can move while layout widths stay constant.
  const cluster_ink = clusters.map(segment => {
    const m = ctx.measureText(segment);
    return [m.actualBoundingBoxLeft, m.actualBoundingBoxRight,
            m.actualBoundingBoxAscent, m.actualBoundingBoxDescent].map(Math.round);
  });
  function raster(character) {
    ctx.clearRect(0,0,64,64);
    ctx.fillText(character,8,44);
    return ctx.getImageData(0,0,64,64).data;
  }
  const missing = raster('\u{10ffff}');
  const evidence = [];
  const visibleReference = missing.some(channel => channel !== 0);
  for (const ch of new Set(text.slice(0,512))) {
    if (ch === '\uFFFD') {
      evidence.push(ch);
    } else if (visibleReference && !/\s|\p{M}|\p{Cf}/u.test(ch)) {
      const data = raster(ch);
      if (data.every((value,i) => value === missing[i])) evidence.push(ch);
    }
  }
  const glyph_evidence = evidence.map(ch =>
    'U+' + ch.codePointAt(0).toString(16).toUpperCase().padStart(4,'0'));
  return {advances,cluster_ink,clusters,
          loaded_family:faces.length === 1 && faces[0].status === 'loaded' ? family : '',
          glyph_evidence,font_size:style.fontSize,lines,
          overflow, vertical_overflow:vertical, clipped, visible, overlap,
          font:style.fontFamily, text, font_failed:faces.some(f => f.status === 'error'),
          suspect_glyph:glyph_evidence.length > 0,
          box:box.toJSON()};
}
"""


def _rows(path: Path, demo: bool) -> list[tuple[str, str, str]]:
    rows = []
    seen = set()
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        columns = line.split("\t")
        if len(columns) != 2 or not all(c.strip() for c in columns):
            raise ValueError(f"Expected text and feature separated by a tab on row {n}")
        value, feature = columns
        value = value.replace("\\n", "\n")
        if value in seen:
            raise ValueError(f"Duplicate text on row {n}")
        seen.add(value)
        key = f"{n:02}" if demo else hashlib.sha256(value.encode()).hexdigest()[:16]
        rows.append((key, value, feature))
    if not rows or (demo and len(rows) != 25):
        raise ValueError("Incomplete corpus")
    return rows


def _fixture(kind: str, rows: list[tuple[str, str, str]]) -> str:
    parts = ['<!doctype html><meta charset="utf-8"><body>']
    for key, value, _ in rows:
        tag = TAGS[kind]
        association = f' for="field-{key}"' if tag == "label" else ""
        field = f'<input id="field-{key}">' if tag == "label" else ""
        parts.append(
            f'<article><{tag} class="component" id="{kind}-{key}"{association}>'
            f"<span>{html.escape(value)}</span></{tag}>{field}</article>"
        )
    return "".join(parts) + "</body>"


def _face(family: str, data: bytes) -> str:
    url = base64.b64encode(data).decode()
    return f"@font-face{{font-family:{family};src:url(data:font/ttf;base64,{url})}}"


def _style(page: Page, styles: str, config: dict) -> None:
    # Playwright uses textContent, so CSS containing </style> stays CSS.
    page.add_style_tag(content=styles + FREEZE)
    page.evaluate(
        """([scale, weight]) => {
      if (scale !== 1) {
        const sizes = [...document.querySelectorAll('body,body *')].map(
          el => [el, parseFloat(getComputedStyle(el).fontSize)]);
        for (const [el, size] of sizes) el.style.setProperty('font-size',size*scale+'px','important');
      }
      if (weight) {
        for (const el of document.querySelectorAll('body,body *'))
          el.style.setProperty('font-weight',weight,'important');
      }
      document.body.getBoundingClientRect();
    }""",
        [config.get("text_scale", 1), config.get("font_weight")],
    )
    # wait_for_function internally evaluates a string, blocked by some script CSPs.
    ready = page.evaluate(
        """async timeout => {
          let timer;
          try {
            return await Promise.race([
              document.fonts.ready.then(() => true),
              new Promise(resolve => { timer = setTimeout(() => resolve(false), timeout); })
            ]);
          } finally {
            clearTimeout(timer);
          }
        }""",
        config.get("timeout", 10000),
    )
    if not ready:
        raise PlaywrightTimeout("Timed out waiting for document fonts")


def _allowed(base: str, url: str) -> bool:
    source, target = urlsplit(base), urlsplit(url)
    if (source.scheme, source.netloc) != (target.scheme, target.netloc):
        return False
    if source.scheme == "file":
        return (
            Path(unquote(target.path))
            .resolve()
            .is_relative_to(Path(unquote(source.path)).resolve().parent)
        )
    return source.scheme in {"http", "https"}


def _fonts(session: CDPSession | None, selector: str) -> list[str]:
    if not session:
        return []
    root = session.send("DOM.getDocument", {"depth": 0})["root"]["nodeId"]
    node = session.send("DOM.querySelector", {"nodeId": root, "selector": selector})["nodeId"]
    if not node:
        return []
    fonts = session.send("CSS.getPlatformFontsForNode", {"nodeId": node})["fonts"]
    return sorted({f["familyName"] for f in fonts if f["glyphCount"]})


def _check_area(width: float, height: float) -> None:
    if width > 65535 or height > 65535 or width * height > 48_000_000:
        raise ValueError("Capture too large. Reduce viewport width or split the corpus.")


def _save_fixture(
    page: Page,
    directory: Path,
    width: int,
    kind: str,
    rows: list,
    styles: str,
    config: dict,
    cases: dict,
) -> None:
    page.set_content(_fixture(kind, rows))
    page.evaluate("lang => document.documentElement.lang = lang", config.get("language", "hi-IN"))
    _style(page, styles, config)
    items = page.locator(".component").evaluate_all(f"els => els.map(el => ({MEASURE})(el,true))")
    if len(items) != len(rows):
        raise ValueError("Fixture inventory differs")
    _check_area(
        *page.evaluate(
            "[document.documentElement.scrollWidth,document.documentElement.scrollHeight]"
        )
    )
    sheet = Image.open(io.BytesIO(page.screenshot(full_page=True, scale="css"))).convert("RGB")
    for (key, text, feature), item in zip(rows, items, strict=True):
        name = f"{width}-{kind}-{key}"
        rect = item.pop("box")
        _check_area(rect["width"], rect["height"])
        crop = tuple(round(rect[k]) for k in ("left", "top", "right", "bottom"))
        if rect["width"] < 1 or rect["height"] < 1:
            item["visible"] = False
            image = Image.new("RGB", (1, 1), "white")
        else:
            image = sheet.crop(crop)
        image.save(directory / f"{name}.png")
        cases[name] = dict(
            item,
            component=kind,
            width=width,
            feature=feature,
            expected=text,
            selector=f"#{kind}-{key}",
            missing=False,
            fonts=[],
            fallback=item["font_failed"],
        )


def _save_app(
    page: Page, directory: Path, width: int, config: dict, styles: str, cases: dict
) -> None:
    base = config["base_url"]
    session = None
    browser = page.context.browser
    if browser and browser.browser_type.name == "chromium":
        session = page.context.new_cdp_session(page)
        session.send("DOM.enable")
        session.send("CSS.enable")
    current = None
    styled = False
    for component in config["components"]:
        name, selector = component["name"], component["selector"]
        if not re.fullmatch(r"[a-zA-Z0-9_-]+", name):
            raise ValueError("Invalid component name")
        url = urljoin(base, component.get("route", ""))
        if not _allowed(base, url):
            raise ValueError("Component route is outside the configured origin")
        if current != url:
            response = page.goto(url)
            if response and not response.ok:
                raise RuntimeError(f"Application returned HTTP {response.status}")
            current = url
            styled = False
        node = page.locator(selector)
        key = f"{width}-{name}"
        path = directory / f"{key}.png"
        item = {
            "component": name,
            "selector": selector,
            "width": width,
            "feature": "application",
            "expected": component.get("text"),
            "text": "",
            "visible": False,
            "missing": True,
            "lines": 0,
            "font": "",
            "fonts": [],
            "overflow": False,
            "vertical_overflow": False,
            "clipped": False,
            "overlap": False,
            "font_failed": False,
            "fallback": False,
            "suspect_glyph": False,
            "advances": [],
            "font_size": "",
            "glyph_evidence": [],
        }
        cases[key] = item
        try:
            node.wait_for(state="attached")
        except PlaywrightTimeout:
            Image.new("RGB", (1, 1), "white").save(path)
            continue
        if not styled:
            _style(page, styles, config)
            styled = True
        if node.is_visible():
            node.scroll_into_view_if_needed()
        item.update(node.evaluate(MEASURE, False))
        rect = item.pop("box")
        _check_area(rect["width"], rect["height"])
        item["missing"] = False
        if node.is_visible():
            node.screenshot(path=path, animations="disabled", scale="css")
            item["fonts"] = _fonts(session, selector)
        else:
            Image.new("RGB", (1, 1), "white").save(path)
        item["fallback"] = item["font_failed"] or len(item["fonts"]) > 1


def capture(browser: Browser, directory: Path, css: str, config: dict) -> None:
    """Capture a complete inventory into a fresh staging directory supplied by the caller."""
    directory.mkdir(parents=True, exist_ok=True)
    base = config.get("base_url", "")
    corpus = Path(config.get("corpus") or DATA / "corpus.tsv")
    font = Path(config.get("font") or DATA / "NotoSansDevanagari-Regular.ttf")
    font_data = font.read_bytes()
    rows = [] if base else _rows(corpus, not config.get("corpus"))
    local_fonts = {"Main": font_data} if rows or config.get("font") else {}
    if base:
        styles = ""
        if config.get("font"):
            styles = _face("Main", font_data) + "body,body *{font-family:Main!important}"
    else:
        local_fonts["Diagnostic"] = (DATA / "AksharDiagnostic.ttf").read_bytes()
        styles = (
            _face("Main", font_data)
            + _face("Diagnostic", local_fonts["Diagnostic"])
            + "@layer akshar_defaults {"
            + STYLE
            + "}"
        )
    cases: dict = {}
    language = config.get("language", "hi-IN")
    scale = config.get("scale", 1)
    color = config.get("color_scheme", "light")

    def restrict(route: Route) -> None:
        if base and _allowed(base, route.request.url):
            route.continue_()
        else:
            route.abort()

    for width in config.get("viewports", [320, 800]):
        page = browser.new_page(
            viewport={"width": width, "height": 720},
            device_scale_factor=scale,
            locale=language,
            color_scheme=color,
            reduced_motion="reduce",
            service_workers="block",
        )
        try:
            page.set_default_timeout(config.get("timeout", 10000))
            page.context.route("**/*", restrict)
            if base:
                _save_app(page, directory, width, config, styles + css, cases)
            else:
                # Bound the raster height for long corpora and high pixel ratios.
                for kind in TAGS:
                    for start in range(0, len(rows), 25):
                        _save_fixture(
                            page,
                            directory,
                            width,
                            kind,
                            rows[start : start + 25],
                            styles + css,
                            config,
                            cases,
                        )
        finally:
            page.close()
    for family, data in local_fonts.items():
        inspect_outlines(cases, family, data)
    metadata = {
        "browser": browser.browser_type.name,
        "chromium": browser.version,
        "browser_version": browser.version,
        "font_weight": config.get("font_weight"),
        "text_scale": config.get("text_scale", 1),
        "corpus_sha256": hashlib.sha256(corpus.read_bytes()).hexdigest() if rows else "",
        "font_sha256": hashlib.sha256(font_data).hexdigest() if rows or config.get("font") else "",
        "css_sha256": hashlib.sha256(css.encode()).hexdigest(),
        "scale": scale,
        "color_scheme": color,
        "language": language,
        "cases": cases,
    }
    (directory / "index.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8"
    )
