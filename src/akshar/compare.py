"""Compare observed typography and visual measurements, keeping warnings separate."""

from pathlib import Path

from PIL import Image, ImageChops


def pixel_delta(left: Path, right: Path, threshold: int) -> tuple[int, tuple | None, bool]:
    with Image.open(left) as a, Image.open(right) as b:
        size = max(a.width, b.width), max(a.height, b.height)
        frames = []
        for image in (a, b):
            canvas = Image.new("RGB", size, "white")
            canvas.paste(image.convert("RGB"))
            frames.append(canvas)
        channels = ImageChops.difference(*frames).split()
        peak = ImageChops.lighter(ImageChops.lighter(channels[0], channels[1]), channels[2])
        mask = peak.point(lambda value: 255 if value > threshold else 0)
        return mask.histogram()[255], mask.getbbox(), a.size != b.size


def compare(old: dict | None, new: dict, base: Path | None, crops: Path, config: dict) -> dict:
    reference = old["cases"] if old else {}
    current = new["cases"]
    result = dict(
        total=len(current.keys() | reference.keys()),
        chromium=new.get("chromium", ""),
        environment={k: v for k, v in new.items() if k != "cases"},
        failures=[],
        warnings=[],
        passed=[],
    )
    checks = config.get("checks", {})
    for key in sorted(current.keys() | reference.keys()):
        before = reference.get(key, {})
        after = current.get(key, {})
        row = after or before
        errors: list[dict] = []
        warnings: list[dict] = []

        def add(
            code, message, evidence, suggestion, warning=False, errors=errors, warnings=warnings
        ):
            bucket = warnings if warning else errors
            bucket.append(
                dict(
                    code=code,
                    severity="warning" if warning else "error",
                    message=message,
                    evidence=str(evidence),
                    confidence="heuristic" if warning else "measured",
                    suggestion=suggestion,
                )
            )

        changed, bounds = 0, None
        if old and (not before or not after):
            add(
                "inventory",
                "Fixture added or removed",
                key,
                "Review coverage and update the approved inventory.",
            )
        if after:
            if after.get("missing") or (checks.get("visibility", True) and not after["visible"]):
                add(
                    "visibility",
                    "Missing or invisible text",
                    after.get("selector"),
                    "Check the selector and visibility styles.",
                )
            expected = after.get("expected")
            if checks.get("text", True) and expected is not None and after.get("text") != expected:
                add(
                    "text",
                    "Unexpected Unicode text",
                    repr(expected),
                    "Compare expected and rendered code points.",
                )
            for check, field, message, hint in [
                ("overflow", "overflow", "Horizontal overflow", "Inspect width and white-space."),
                (
                    "overflow",
                    "vertical_overflow",
                    "Vertical overflow",
                    "Inspect height and line spacing.",
                ),
                ("clipping", "clipped", "Possible clipping", "Inspect overflow and clip-path."),
                (
                    "font_loading",
                    "font_failed",
                    "Font failed to load",
                    "Check the font URL and format.",
                ),
                (
                    "font_fallback",
                    "fallback",
                    "Possible fallback font",
                    "Review the fonts used for this text.",
                ),
                (
                    "missing_glyphs",
                    "suspect_glyph",
                    "Possible missing glyph",
                    "Verify font coverage for the affected text.",
                ),
                (
                    "overlap",
                    "overlap",
                    "Possible overlap",
                    "Inspect adjacent and positioned elements.",
                ),
            ]:
                if checks.get(check, True) and after.get(field):
                    add(
                        check,
                        message,
                        after.get("fonts")
                        if check.startswith("font")
                        else after.get("glyph_evidence", field)
                        if field == "suspect_glyph"
                        else field,
                        hint,
                        warning=field in ("overlap", "fallback", "suspect_glyph", "clipped"),
                    )
        if before and after and base is not None:
            if checks.get("text", True) and before.get("text") != after.get("text"):
                add(
                    "content",
                    "Text changed",
                    repr(before.get("text")),
                    "Review the change in copy.",
                )
            if checks.get("wrapping", True) and before.get("lines") != after.get("lines"):
                add(
                    "wrapping",
                    "Line count changed",
                    f"{before.get('lines')} → {after.get('lines')}",
                    "Review wrapping at this width.",
                )
            changed, bounds, resized = pixel_delta(
                base / f"{key}.png", crops / f"{key}.png", config.get("threshold", 0)
            )
            if checks.get("visual", True) and (
                resized or changed > config.get("max_diff_pixels", 0)
            ):
                add(
                    "visual",
                    "Crop resized" if resized else "Pixels changed",
                    f"{changed} pixels, bounds {bounds}",
                    "Review the overlay and font metrics.",
                )
            if (
                before.get("text") == after.get("text")
                and before.get("advances") != after.get("advances")
                and before.get("font_size") == after.get("font_size")
            ):
                add(
                    "position",
                    "Grapheme advances changed",
                    "Range widths differ at the same font size",
                    "Review glyph positioning, spacing and fallback.",
                    True,
                )
            elif (
                before.get("text") == after.get("text")
                and before.get("font_size") == after.get("font_size")
                and not after.get("suspect_glyph")
                and before.get("clusters") == after.get("clusters")
                and before.get("cluster_ink")
                and after.get("cluster_ink")
            ):
                shifts = [
                    f"{i + 1} {cluster!r}: {a} → {b}"
                    for i, (cluster, a, b) in enumerate(
                        zip(after["clusters"], before["cluster_ink"], after["cluster_ink"])
                    )
                    if a != b
                ]
                if shifts:
                    add(
                        "position",
                        "Grapheme ink bounds changed at equal advances",
                        ", ".join(shifts[:5]),
                        "Inspect mark placement and font substitutions in the crops.",
                        True,
                    )
            # Chromium may return no painted fonts for an invisible element.
            # The computed CSS stack is still comparable in that case.
            present = not (before.get("missing") or after.get("missing"))
            painted = before.get("visible") and after.get("visible")
            if present and (
                before.get("font") != after.get("font")
                or (painted and before.get("fonts") != after.get("fonts"))
            ):
                add(
                    "font-change",
                    "Font metadata changed",
                    after.get("font"),
                    "Inspect the computed stack and actual font selection.",
                    True,
                )
        if not errors and not warnings:
            result["passed"].append(key)
            continue
        target = "failures" if errors else "warnings"
        result[target].append(
            dict(
                id=key,
                text=row.get("text", ""),
                feature=row.get("feature", ""),
                changed_pixels=changed,
                bounds=bounds,
                before=before,
                after=after,
                diagnostics=errors + warnings,
                width=row.get("width"),
                component=row.get("component"),
                selector=row.get("selector"),
                browser=new.get("browser"),
            )
        )
    return result
