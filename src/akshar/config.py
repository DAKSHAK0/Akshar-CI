"""Validate user configuration before starting a browser or writing reports."""

import re
from pathlib import Path
from urllib.parse import unquote, urlsplit

import yaml

BROWSERS = ("chromium", "firefox", "webkit")
CHECKS = {
    "clipping",
    "overflow",
    "missing_glyphs",
    "font_fallback",
    "font_loading",
    "overlap",
    "wrapping",
    "text",
    "visibility",
    "visual",
}
DEFAULTS: dict = {
    "browser": "chromium",
    "language": "hi-IN",
    "viewports": [320, 800],
    "scale": 1,
    "color_scheme": "light",
    "timeout": 10000,
    "threshold": 0,
    "max_diff_pixels": 0,
    "checks": {},
}
FIELDS = set(DEFAULTS) | {
    "project",
    "base_url",
    "components",
    "baseline",
    "output",
    "css",
    "font",
    "corpus",
    "font_weight",
    "text_scale",
}
IDENTIFIER = re.compile(r"[a-zA-Z0-9_-]{1,128}")


class ConfigLoader(yaml.SafeLoader):
    """Reject duplicate keys, especially conflicting check and path settings."""

    def construct_mapping(self, node, deep=False):
        seen = set()
        for key, _ in node.value:
            if key.tag != "tag:yaml.org,2002:str" or key.value in seen:
                raise ValueError(f"Invalid or duplicate key at line {key.start_mark.line + 1}")
            seen.add(key.value)
        return super().construct_mapping(node, deep=deep)


def _string(value, name: str) -> str:
    if not isinstance(value, str) or not value.strip() or "\0" in value:
        raise ValueError(f"{name} must be a nonempty string")
    return value


def _location(value: str, root: Path) -> str:
    parsed = urlsplit(value)
    if parsed.scheme in ("http", "https"):
        if not parsed.hostname or parsed.username is not None or parsed.port == 0:
            raise ValueError("Expected an HTTP(S) host without embedded credentials")
        if "\\" in value or any(char.isspace() for char in value):
            raise ValueError("Encode whitespace and remove backslashes from URLs")
        return value
    if parsed.netloc or parsed.scheme not in ("", "file"):
        raise ValueError("Use an HTTP(S) URL or a local HTML file")
    path = root / (unquote(parsed.path) if parsed.scheme else value)
    if not path.is_file():
        raise ValueError(f"Local page does not exist: {path}")
    return path.resolve().as_uri()


def _components(items: list) -> None:
    if not isinstance(items, list) or not items:
        raise ValueError("components must be a nonempty list")
    names = set()
    for item in items:
        if not isinstance(item, dict) or item.keys() - {"name", "selector", "route", "text"}:
            raise ValueError("Each component supports name, selector, route and text")
        name = _string(item.get("name"), "component name")
        if not IDENTIFIER.fullmatch(name) or name.casefold() in names:
            raise ValueError(f"Invalid or duplicate component name: {name}")
        names.add(name.casefold())
        _string(item.get("selector"), "CSS selector")
        if "text" in item:
            _string(item["text"], "expected text")
        route = item.get("route", "")
        if not isinstance(route, str) or "\0" in route:
            raise ValueError("Component route must be a string")
        parts = urlsplit(route)
        if parts.scheme or parts.netloc or "\\" in route or route.startswith("//"):
            raise ValueError("Component route must be relative to base_url")
        if ".." in unquote(parts.path).split("/"):
            raise ValueError("Component route cannot traverse parent directories")


def load_config(path: Path | None = None, url: str | None = None) -> dict:
    """Return a fresh configuration. A positional scan URL is relative to cwd."""
    return validate_config(read_settings(path), path, url)


def read_settings(path: Path | None) -> dict:
    raw = {}
    if path:
        try:
            raw = yaml.load(path.read_text(encoding="utf-8"), Loader=ConfigLoader)
        except yaml.YAMLError as exc:
            raise ValueError(f"Invalid YAML in {path}: {exc}") from exc
        if not isinstance(raw, dict):
            raise ValueError("Expected a YAML mapping")
    return raw


def validate_config(raw: dict, path: Path | None, url: str | None) -> dict:
    root = path.absolute().parent if path else Path.cwd()
    if path:
        unknown = raw.keys() - FIELDS
        if unknown:
            raise ValueError(f"Unknown configuration fields: {sorted(unknown)}")
    config = {**DEFAULTS, "checks": {}, "viewports": list(DEFAULTS["viewports"]), **raw}
    for name in ("project", "language"):
        if name in config:
            _string(config[name], name)
    if config["browser"] not in BROWSERS:
        raise ValueError(f"browser must be one of {BROWSERS}")
    if config["color_scheme"] not in ("light", "dark"):
        raise ValueError("color_scheme must be light or dark")
    for name, low, high in (
        ("timeout", 1, 300000),
        ("threshold", 0, 255),
        ("max_diff_pixels", 0, 2**31 - 1),
        ("font_weight", 1, 1000),
    ):
        if name in config and (type(config[name]) is not int or not low <= config[name] <= high):
            raise ValueError(f"{name} must be an integer from {low} to {high}")
    for name in ("scale", "text_scale"):
        value = config.get(name, 1)
        if type(value) not in (int, float) or not 0.25 <= value <= 4:
            raise ValueError(f"{name} must be between 0.25 and 4")
    widths = config["viewports"]
    if (
        not isinstance(widths, list)
        or not widths
        or any(type(width) is not int or not 1 <= width <= 8192 for width in widths)
        or len(widths) != len(set(widths))
    ):
        raise ValueError("viewports must contain unique integer widths from 1 to 8192")
    checks = config["checks"]
    if (
        not isinstance(checks, dict)
        or checks.keys() - CHECKS
        or any(type(flag) is not bool for flag in checks.values())
    ):
        raise ValueError(f"Use boolean check settings for {sorted(CHECKS)}")
    for key in ("baseline", "output", "css", "font", "corpus"):
        if key in config:
            asset = root / _string(config[key], key)
            if key in ("css", "font", "corpus") and not asset.is_file():
                raise ValueError(f"Missing {key} file: {asset}")
            config[key] = str(asset)
    if url is not None:
        config["base_url"] = _location(_string(url, "URL"), Path.cwd())
    elif "base_url" in config:
        config["base_url"] = _location(_string(config["base_url"], "base_url"), root)
    if "base_url" in config:
        if "corpus" in config:
            raise ValueError("corpus only applies to generated fixtures")
        config.setdefault("components", [{"name": "page", "selector": "body"}])
        _components(config["components"])
    elif "components" in config:
        raise ValueError("Set base_url when choosing components")
    return config
