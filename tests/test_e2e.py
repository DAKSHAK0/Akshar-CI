"""Exercise the public console script from outside the repository."""

import hashlib
import json
import os
import subprocess
from pathlib import Path

import pytest

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "checkout"
BROWSER = os.environ.get("AKSHAR_TEST_BROWSER", "chromium")


def cli(directory, action, *options, status=0):
    result = subprocess.run(
        [
            "akshar",
            action,
            "--browser",
            BROWSER,
            "--config",
            EXAMPLE / "akshar.yml",
            *options,
        ],
        cwd=directory,
        check=False,
        capture_output=True,
        text=True,
        timeout=90,
    )
    assert result.returncode == status, (result.stdout, result.stderr)


def fingerprints(directory):
    return {
        file.relative_to(directory): hashlib.sha256(file.read_bytes()).digest()
        for file in directory.rglob("*")
        if file.is_file()
    }


def test_checkout(tmp_path):
    approved = tmp_path / "approved"
    cli(tmp_path, "baseline", "--baseline", approved)
    original = fingerprints(approved)
    assert len(list(approved.glob("*.png"))) == 10
    cli(tmp_path, "check", "--baseline", approved, "--out", "clean")
    control = json.loads((tmp_path / "clean/report.json").read_text())
    assert control["total"] == 10 and control["failures"] == []
    cli(
        tmp_path,
        "check",
        "--baseline",
        approved,
        "--out",
        "changed",
        "--css",
        EXAMPLE / "regression.css",
        status=1,
    )
    report = json.loads((tmp_path / "changed/report.json").read_text())
    assert report["total"] == 10
    assert {case["id"] for case in report["failures"]} == {
        "320-checkout-title",
        "320-delivery",
        "800-delivery",
        "320-pay",
        "800-pay",
    }
    for case in report["failures"]:
        if case["id"].endswith("-delivery"):
            codes = {d["code"] for d in case["diagnostics"]}
            assert "visibility" in codes and "font-change" not in codes
    assert (tmp_path / "changed/report.html").is_file()
    paths = ("--baseline", approved, "--out", "changed")
    other = "firefox" if BROWSER == "chromium" else "chromium"
    cli(tmp_path, "approve", *paths, "--browser", other, status=4)
    assert fingerprints(approved) == original
    assert not (tmp_path / "approved.history").exists()
    cli(tmp_path, "check", "--baseline", approved, "--out", "approved.history", status=2)
    assert not (tmp_path / "approved.history").exists()

    # A browser typo can stop argparse before it reaches the target directory.
    clean = ("--baseline", approved, "--out", "clean")
    cli(tmp_path, "check", "--browser", "chromiun", *clean, status=2)
    cli(tmp_path, "approve", *clean, status=4)
    cli(tmp_path, "approve", *clean, "--id", "320-pay", status=4)
    assert (tmp_path / "clean/report.json").is_file()
    assert not (tmp_path / "changed/.akshar-invalid").exists()
    cli(tmp_path, "check", *paths, "--css", "missing.css", status=2)
    cli(tmp_path, "approve", *paths, "--id", "320-pay", status=4)
    cli(tmp_path, "approve", *paths, status=4)
    assert fingerprints(approved) == original


def test_identical_custom_css(tmp_path):
    css = tmp_path / "theme.css"
    css.write_text("button { background-color: #692894; }")
    options = ("--baseline", "approved", "--css", css)
    cli(tmp_path, "baseline", *options)
    cli(tmp_path, "check", *options, "--out", "same")
    cli(tmp_path, "check", "--baseline", "approved", "--out", "default", status=1)
    report = json.loads((tmp_path / "default/report.json").read_text())
    assert {case["id"] for case in report["failures"]} == {"320-pay", "800-pay"}


@pytest.mark.parametrize("corruption", ["index.json", "320-pay.png"])
def test_corrupt_reference(tmp_path, corruption):
    cli(tmp_path, "baseline", "--baseline", "approved")
    path = tmp_path / "approved" / corruption
    assert path.is_file()
    path.write_bytes(b"corrupt")
    cli(tmp_path, "check", "--baseline", "approved", "--out", "broken", status=4)
    assert path.read_bytes() == b"corrupt"
