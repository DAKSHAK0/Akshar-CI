"""Generate the OFL diagnostic derivative. Requires fonttools==4.61.1."""
from pathlib import Path
from fontTools.ttLib import TTFont

root = Path(__file__).resolve().parents[1] / "src" / "akshar" / "data"
font = TTFont(root / "NotoSansDevanagari-Regular.ttf", recalcTimestamp=False)
glyph = font.getBestCmap()[ord("ऊ")]
font["glyf"][glyph] = font["glyf"][".notdef"]
font["hmtx"][glyph] = font["hmtx"][".notdef"]
for record in font["name"].names:
    if record.nameID in (1, 3, 4, 6, 16):
        record.string = "AksharDiagnostic".encode(record.getEncoding())
font.save(root / "AksharDiagnostic.ttf")
