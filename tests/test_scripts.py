import csv
import io
import json
import runpy
from pathlib import Path

import pytest
import yaml

from akshar.render import _rows

ROOT = Path(__file__).resolve().parents[1] / "corpus"
audit = runpy.run_path(str(ROOT / "audit.py"))


@pytest.mark.parametrize(
    "code,name,start,cluster",
    [
        ("bn", "Bengali", 0x0980, "ক্ষ"),
        ("gu", "Gujarati", 0x0A80, "જ્ઞ"),
        ("ta", "Tamil", 0x0B80, "ள்ளி"),
        ("te", "Telugu", 0x0C00, "క్ష్య"),
    ],
)
def test_script_inventory(code, name, start, cluster):
    config = yaml.safe_load((ROOT / f"{code}.yml").read_text())
    assert config["language"] == f"{code}-IN"
    assert config["viewports"] == [320, 800]
    assert Path(config["font"]).name == f"NotoSans{name}-Regular.ttf"
    assert config["baseline"] == f"../out/{code}-ref"
    assert config["output"] == f"../out/{code}-check"
    path = ROOT / config["corpus"]
    rows = _rows(path, False)
    assert len({key for key, _, _ in rows}) == 16
    assert any(cluster in text for _, text, _ in rows)
    assert any("\n" in text for _, text, _ in rows)
    chars = audit["required_characters"](path)
    assert chars == set("".join(text for _, text, _ in rows)) - {"\n"}
    assert all(start <= ord(c) < start + 128 or c in " \u200c" for c in chars)
    assert chr(start + 0x67) in chars


def test_sheet_preserves_controls_and_starts_pending(tmp_path):
    index = tmp_path / "index.json"
    case = {"expected": "क्\u200dष\nक", "feature": "=test"}
    index.write_text(json.dumps({"cases": {"320-label-01": case}}))
    output = io.StringIO()
    audit["sheet"](index, output)
    output.seek(0)
    (row,) = csv.DictReader(output, delimiter="\t")
    assert row["image"] == "320-label-01.png"
    assert row["expected"] == "क्\u200dष\\nक"
    assert row["codepoints"] == "U+0915 U+094D U+200D U+0937 U+000A U+0915"
    assert row["verdict"] == "pending"
    assert row["focus"] == "'=test"
    assert not row["reviewer_id"]
