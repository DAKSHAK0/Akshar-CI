"""Supplement browser evidence with outlines from locally supplied fonts only."""

from io import BytesIO
from unicodedata import category, combining

from fontTools.pens.recordingPen import RecordingPen  # type: ignore[import-untyped]
from fontTools.ttLib import TTFont, TTLibError  # type: ignore[import-untyped]


def _candidates(item: dict) -> dict[str, None]:
    # Virama clusters can substitute an entirely different ligature outline.
    clusters = item["clusters"] or [item["text"][:512]]
    return dict.fromkeys(
        ch
        for cluster in clusters
        if not any(combining(c) == 9 for c in cluster)
        for ch in cluster[:512]
    )


def inspect_outlines(cases: dict, family: str, data: bytes) -> None:
    """Look for explicit cmap entries that duplicate the visible glyph-zero outline."""
    selected = [item for item in cases.values() if item.get("loaded_family") == family]
    if not selected:
        return
    try:
        with TTFont(BytesIO(data)) as font:
            cmap = font.getBestCmap() or {}
            glyphs = font.getGlyphSet()

            def outline(name: str) -> list:
                pen = RecordingPen()
                if "glyf" in font:
                    # Read original coordinates, without a side-bearing translation.
                    font["glyf"][name].draw(pen, font["glyf"])
                else:
                    glyphs[name].draw(pen)
                return pen.value

            zero = outline(font.getGlyphName(0))
            if not zero:
                return
            chars = {ch for item in selected for ch in _candidates(item)}
            matches = {
                ch
                for ch in chars
                if category(ch)[0] not in "CZ"
                and ord(ch) in cmap
                and outline(cmap[ord(ch)]) == zero
            }
    except (TTLibError, KeyError, NotImplementedError):
        # Some browser-supported formats have no outlines accessible to this parser.
        return
    for item in selected:
        for ch in _candidates(item):
            if ch in matches:
                code = f"U+{ord(ch):04X}"
                if code not in item["glyph_evidence"]:
                    item["glyph_evidence"].append(code)
                item.setdefault("notdef_matches", []).append(code)
                item["suspect_glyph"] = True
