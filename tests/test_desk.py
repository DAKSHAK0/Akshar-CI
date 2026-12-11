import csv
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

SCRIPT = Path(__file__).resolve().parents[1] / "corpus" / "audit.py"


def test_desk(tmp_path):
    image = tmp_path / "button.png"
    Image.new("RGB", (100, 30), "white").save(image)
    (tmp_path / "label.png").write_bytes(image.read_bytes())
    data = {
        "expected": "अगला </script>",
        "feature": "focus",
        "sha256": hashlib.sha256(image.read_bytes()).hexdigest(),
    }
    index = tmp_path / "index.json"
    index.write_text(json.dumps({"cases": {"button": data, "label": data}}))
    dest = tmp_path / "desk.html"
    cmd = [sys.executable, str(SCRIPT), "desk", str(index), str(dest)]
    subprocess.run(cmd, check=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("AKSHAR_CHROME"))
        p = browser.new_page()
        p.goto(dest.as_uri())
        assert p.inner_text("#expected") == data["expected"]
        assert p.locator("#image").evaluate("el=>el.naturalWidth") == 100
        p.click("#zoom")
        assert p.locator("#image").evaluate("el=>el.width") == 200
        p.fill("#id", "R07")
        p.select_option("#verdict", "revise")
        p.click("#record")
        assert "severity" in p.inner_text("#message")
        p.select_option("#severity", "major")
        p.fill("#observation", "=formula")
        p.fill("#change", 'Fix "mark"\nnext')
        p.click("#record")
        assert p.input_value("#jump") == "2"
        assert p.is_disabled("#role")
        with p.expect_download() as draft:
            p.click("#draft")
        p.reload()
        bad = json.loads(draft.value.path().read_text())
        bad["digest"] = "different"
        p.set_input_files(
            "#file",
            {
                "name": "bad.json",
                "mimeType": "application/json",
                "buffer": json.dumps(bad).encode(),
            },
        )
        p.wait_for_selector("text=Invalid draft", state="attached")
        p.set_input_files("#file", draft.value.path())
        p.wait_for_selector("text=Draft restored.")
        with p.expect_download() as export:
            p.click("#export")
        with export.value.path().open(newline="", encoding="utf-8") as file:
            one, two = csv.DictReader(file, delimiter="\t")
        assert one["observation"] == "'=formula"
        assert one["proposed_change"] == 'Fix "mark"\nnext'
        assert one["reviewer_id"] == "R07" and one["verdict"] == "revise"
        assert two["verdict"] == "pending" and not two["reviewer_id"]
        p.select_option("#verdict", "uncertain")
        p.fill("#observation", "Check spacing")
        with p.expect_download() as partial:
            p.click("#draft")
        assert "Check that the draft downloaded" in p.inner_text("#message")
        snapshot = json.loads(partial.value.path().read_text())
        assert snapshot["records"][1][0] == "pending"
        assert snapshot["inProgress"] == ["uncertain", "", "Check spacing", ""]
        p.reload()
        p.set_input_files("#file", partial.value.path())
        p.wait_for_selector("text=Complete this case")
        assert p.input_value("#verdict") == "uncertain"
        assert p.input_value("#observation") == "Check spacing"
        assert p.inner_text("#count").startswith("1 of 2 reviewed")
        p.click("#export")
        assert "Add severity" in p.inner_text("#message")
        p.select_option("#severity", "minor")
        p.fill("#change", "Inspect the mark")
        with p.expect_download() as completed:
            p.click("#export")
        with completed.value.path().open(newline="", encoding="utf-8") as file:
            previous, current = csv.DictReader(file, delimiter="\t")
        assert previous == one
        assert current["verdict"] == "uncertain"
        assert current["observation"] == "Check spacing"
        assert current["proposed_change"] == "Inspect the mark"
        browser.close()
    image.write_bytes(b"wrong")
    dest.unlink()
    assert subprocess.run(cmd).returncode != 0
    assert not dest.exists()
