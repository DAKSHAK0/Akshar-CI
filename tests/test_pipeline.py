"""Exercise real comparison, revision, locking and report code with tiny deterministic crops."""

import json
from contextlib import nullcontext
from unittest.mock import Mock

import pytest
from filelock import FileLock
from PIL import Image

from akshar import runner, storage
from akshar.compare import compare, pixel_delta


def measure(**overrides):
    return {
        "visible": True,
        "text": "नमस्ते",
        "font": "Main",
        "fonts": ["Main"],
        "lines": 1,
        "width": 320,
        "component": "label",
        "selector": "label",
        "overflow": False,
        **overrides,
    }


def test_rgb_threshold_bounds_and_resizing(tmp_path):
    left, right = tmp_path / "before.png", tmp_path / "after.png"
    image = Image.new("RGB", (4, 3), "white")
    image.save(left)
    image.putpixel((2, 0), (255, 255, 249))
    image.putpixel((1, 1), (255, 250, 255))
    image.putpixel((3, 2), (251, 255, 255))
    image.save(right)
    assert pixel_delta(left, right, 3) == (3, (1, 0, 4, 3), False)
    assert pixel_delta(left, right, 4) == (2, (1, 0, 3, 2), False)
    assert pixel_delta(left, right, 5) == (1, (2, 0, 3, 1), False)
    assert pixel_delta(left, right, 6) == (0, None, False)
    Image.new("RGB", (4, 6), "white").save(right)
    assert pixel_delta(left, right, 0) == (0, None, True)


def test_diagnostics_and_opt_out(tmp_path):
    row = measure(
        visible=False,
        expected="नाम",
        overflow=True,
        vertical_overflow=True,
        font_failed=True,
        clipped=True,
        fallback=True,
        suspect_glyph=True,
        overlap=True,
    )
    current = {"cases": {"320-name": row}}
    result = compare(None, current, None, tmp_path, {})
    issues = result["failures"][0]["diagnostics"]
    codes = {item["code"] for item in issues}
    assert codes == {
        "visibility",
        "text",
        "overflow",
        "clipping",
        "font_loading",
        "font_fallback",
        "missing_glyphs",
        "overlap",
    }
    assert all(issue["suggestion"] for issue in issues)
    assert sum(issue["code"] == "overflow" for issue in issues) == 2
    options = {"checks": dict.fromkeys(codes, False)}
    assert compare(None, current, None, tmp_path, options)["passed"] == ["320-name"]


def test_noise_tolerance_metadata_and_line_changes(tmp_path):
    old = {"cases": {"label": measure()}}
    new = {"cases": {"label": measure()}}
    reference, candidate = tmp_path / "ref", tmp_path / "candidate"
    for folder, color in [(reference, "white"), (candidate, "black")]:
        folder.mkdir()
        Image.new("RGB", (2, 2), color).save(folder / "label.png")
    assert compare(old, new, reference, candidate, {"max_diff_pixels": 4})["passed"] == ["label"]
    result = compare(old, new, reference, candidate, {"max_diff_pixels": 3})
    assert result["failures"][0]["changed_pixels"] == 4
    Image.new("RGB", (2, 2), "white").save(candidate / "label.png")
    new["cases"]["label"] = measure(font="Main, serif")
    result = compare(old, new, reference, candidate, {})
    assert result["warnings"][0]["changed_pixels"] == 0
    assert not result["failures"]
    new["cases"]["label"] = measure(lines=2, text="नमस्ते!")
    result = compare(old, new, reference, candidate, {})
    assert {d["code"] for d in result["failures"][0]["diagnostics"]} == {"content", "wrapping"}


def fake_capture(browser, folder, css, config):
    folder.mkdir(exist_ok=True)
    if css == "timeout":
        raise TimeoutError("capture timed out")
    cases = {"320-first": measure(), "320-second": measure()}
    if css == "removed":
        cases.pop("320-first")
    for key in cases:
        Image.new("RGB", (8, 5), "black" if css else "white").save(folder / f"{key}.png")
    info = {
        "browser": config.get("browser", "chromium"),
        "chromium": "123",
        "browser_version": "123",
        "scale": 1,
        "language": "hi-IN",
        "color_scheme": "light",
        "cases": cases,
    }
    (folder / "index.json").write_text(json.dumps(info))


@pytest.fixture
def pipeline(tmp_path, monkeypatch):
    runtime = Mock()
    monkeypatch.setattr(runner, "sync_playwright", lambda: nullcontext(runtime))
    monkeypatch.setattr(runner, "capture", fake_capture)
    return tmp_path / "approved", tmp_path / "output"


def test_selective_and_full_approval(pipeline):
    base, output = pipeline
    assert runner.run("baseline", {}, base, output, "") == 0
    original = storage.read(base)
    assert runner.run("baseline", {}, base, output, "") == 2
    assert runner.run("check", {}, base, output, "", inject=True) == 1
    assert runner.run("approve", {}, base, output, "", ids=("unknown",)) == 4
    assert storage.read(base) == original
    assert runner.run("approve", {}, base, output, "", ids=("320-first",)) == 0
    partial = storage.read(base)
    assert partial["revision"] != original["revision"]
    assert partial["cases"]["320-first"] != original["cases"]["320-first"]
    assert partial["cases"]["320-second"] == original["cases"]["320-second"]
    assert storage.read(next((base.parent / "approved.history").iterdir())) == original
    assert runner.run("approve", {}, base, output, "") == 4  # stale candidate
    assert runner.run("check", {}, base, output, "new") == 1
    assert [f["id"] for f in json.loads((output / "report.json").read_text())["failures"]] == [
        "320-second"
    ]
    assert runner.run("approve", {}, base, output, "") == 0
    assert runner.run("check", {}, base, output, "new") == 0


def test_inventory_changes_require_full_approval(pipeline):
    base, output = pipeline
    assert runner.run("baseline", {}, base, output, "") == 0
    assert runner.run("check", {}, base, output, "removed") == 1
    report = json.loads((output / "report.json").read_text())
    assert report["total"] == 2
    missing = next(item for item in report["failures"] if item["id"] == "320-first")
    assert missing["diagnostics"][0]["code"] == "inventory"
    assert runner.run("approve", {}, base, output, "", ids=("320-second",)) == 4


def test_render_errors_replace_old_results_and_preserve_reference(pipeline):
    base, output = pipeline
    assert runner.run("report", {}, base, output, "") == 2
    assert runner.run("baseline", {}, base, output, "timeout") == 3
    assert not base.exists()
    assert runner.run("baseline", {}, base, output, "") == 0
    before = storage.read(base)
    assert runner.run("check", {}, base, output, "") == 0
    assert runner.run("report", {}, base, output, "") == 0
    assert runner.run("check", {}, base, output, "timeout") == 3
    report = json.loads((output / "report.json").read_text())
    assert report["total"] == 0 and "timed out" in report["error"]
    assert "timed out" in (output / "report.html").read_text()
    assert storage.read(base) == before
    assert runner.run("check", {"browser": "firefox"}, base, output, "") == 4
    assert runner.run("scan", {"browser": "webkit"}, base, output, "") == 0
    assert runner.run("approve", {}, base, output, "") == 4


def test_incomplete_demo_is_an_error(pipeline):
    base, output = pipeline
    assert runner.run("demo", {}, base, output, "") == 3
    assert "150" in json.loads((output / "report.json").read_text())["error"]


def test_concurrent_writes_and_unowned_output(pipeline):
    base, output = pipeline
    assert runner.run("baseline", {}, base, output, "") == 0
    revision = storage.read(base)["revision"]
    for locked in (output, base):
        with FileLock(str(locked) + ".lock.tmp"):
            assert runner.run("check", {}, base, output, "") == 3
            assert runner.run("approve", {}, base, output, "") == 3
    assert storage.read(base)["revision"] == revision
    assert not output.exists()
    assert runner.run("check", {}, base, base / "sub", "") == 2
    output.mkdir()
    keep = output / "unrelated"
    keep.write_text("existing")
    assert runner.run("check", {}, base, output, "") == 2
    assert keep.read_text() == "existing"


@pytest.mark.parametrize("damage", ["missing", "manifest", "crop", "link", "empty", "invalid-id"])
def test_snapshot_integrity(pipeline, damage):
    base, output = pipeline
    if damage != "missing":
        assert runner.run("baseline", {}, base, output, "") == 0
        image = base / "320-first.png"
        manifest = base / "index.json"
        if damage == "manifest":
            manifest.write_text("{}")
        elif damage == "crop":
            image.write_bytes(b"corrupt")
        elif damage == "link":
            image.unlink()
            image.symlink_to(base / "320-second.png")
        else:
            info = json.loads(manifest.read_text())
            info["cases"] = {} if damage == "empty" else {"../outside": measure()}
            manifest.write_text(json.dumps(info))
            (base / "index.sha256").write_text(storage.digest(manifest))
    with pytest.raises(storage.BaselineError):
        storage.read(base)
    assert runner.run("check", {}, base, output, "") == 4


def test_publish_rolls_back_if_stage_unavailable(tmp_path):
    target = tmp_path / "output"
    target.mkdir()
    (target / "marker").touch()
    with pytest.raises(OSError):
        storage.publish(tmp_path / "absent", target, tmp_path / "archive")
    assert (target / "marker").exists()


def test_staging_rejects_unsafe_case_ids(tmp_path):
    (tmp_path / "index.json").write_text(json.dumps({"cases": {"../unexpected": measure()}}))
    with pytest.raises(ValueError):
        storage.seal(tmp_path)


def test_publish_absent_stage_leaves_no_destination(tmp_path):
    target = tmp_path / "output"
    with pytest.raises(OSError):
        storage.publish(tmp_path / "absent", target, tmp_path / "archive")
    assert not target.exists()


@pytest.mark.parametrize("variant", ["exact", "extra", "missing", "no-overflow", "hidden"])
def test_demo_requires_healthy_control_and_exact_faults(pipeline, monkeypatch, variant):
    base, output = pipeline
    targets = {"320-heading-24", "320-button-01", "800-button-01", "320-label-16", "800-label-16"}
    if variant == "missing":
        targets.remove("320-button-01")
    if variant == "extra":
        targets.add("800-button-02")

    def capture_demo(browser, folder, css, config):
        folder.mkdir(parents=True, exist_ok=True)
        cases = {}
        for width in (320, 800):
            for kind in ("button", "label", "heading"):
                for number in range(1, 26):
                    case_id = f"{width}-{kind}-{number:02}"
                    faulty = bool(css) and case_id in targets
                    wrapping = case_id == "320-heading-24"
                    cases[case_id] = measure(
                        width=width,
                        component=kind,
                        visible=not (variant == "hidden" and case_id == "800-label-05"),
                        lines=2 if wrapping and not faulty else 1,
                        overflow=wrapping and faulty and variant != "no-overflow",
                    )
                    image = Image.new("RGB", (2, 2), "black" if faulty else "white")
                    image.save(folder / f"{case_id}.png")
        (folder / "index.json").write_text(
            json.dumps({"cases": cases, "browser": "chromium", "chromium": "123"})
        )

    monkeypatch.setattr(runner, "capture", capture_demo)
    assert runner.run("demo", {}, base, output, "") == (0 if variant == "exact" else 1)


@pytest.mark.parametrize("configured", [True, False])
def test_failed_configuration_revokes_approval_until_new_check(pipeline, monkeypatch, configured):
    from akshar.cli import main

    base, output = pipeline
    monkeypatch.chdir(base.parent)
    config = base.parent / "settings.yml"
    config.write_text("baseline: approved\n" + ("output: output\n" if configured else ""))
    if not configured:
        output = base.parent / "out/check"
    options = ["--config", str(config)]
    assert main(["baseline", *options]) == 0
    before = storage.read(base)
    assert main(["check", *options]) == 0
    original = config.read_text()
    config.write_text(original + "css: missing.css\n")
    assert main(["check", *options]) == 2
    config.write_text(original)
    assert (output / runner.INVALID_CHECK).is_file()
    assert main(["report", *options]) == 2
    assert main(["approve", *options]) == 4
    assert storage.read(base) == before
    assert main(["check", *options]) == 0
    assert main(["report", *options]) == 0
    assert main(["approve", *options]) == 0


def test_invalidation_respects_ownership_and_lock(pipeline):
    base, output = pipeline
    output.mkdir()
    runner.invalidate_check(output)
    assert not list(output.iterdir())
    assert runner.run("baseline", {}, base, output, "") == 0
    assert runner.run("check", {}, base, output, "") == 0
    with FileLock(str(output) + ".lock.tmp"):
        runner.invalidate_check(output)
    link = output.parent / "alias"
    link.symlink_to(output, target_is_directory=True)
    runner.invalidate_check(link)
    assert not (output / runner.INVALID_CHECK).exists()


@pytest.mark.parametrize(
    "first,second,warn",
    [
        (measure(), measure(visible=False, fonts=[]), False),
        (measure(visible=False, fonts=[]), measure(), False),
        (measure(), measure(missing=True, visible=False, font="", fonts=[]), False),
        (measure(missing=True, visible=False, font="", fonts=[]), measure(), False),
        (measure(), measure(fonts=["Other"]), True),
        (measure(), measure(visible=False, font="Other", fonts=[]), True),
    ],
)
def test_painted_font_evidence(tmp_path, first, second, warn):
    Image.new("RGB", (5, 5), "white").save(tmp_path / "label.png")
    result = compare(
        {"cases": {"label": first}}, {"cases": {"label": second}}, tmp_path, tmp_path, {}
    )
    codes = {
        d["code"] for row in result["failures"] + result["warnings"] for d in row["diagnostics"]
    }
    assert ("font-change" in codes) == warn


@pytest.mark.parametrize("linked", [False, True])
def test_approval_requires_original_output_marker(pipeline, linked):
    base, output = pipeline
    assert runner.run("baseline", {}, base, output, "") == 0
    assert runner.run("check", {}, base, output, "new") == 1
    before = storage.read(base)
    marker = output / ".akshar-run"
    marker.unlink()
    if linked:
        marker.symlink_to(output / "report.json")
    runner.invalidate_check(output)
    assert runner.run("approve", {}, base, output, "") == 4
    assert runner.run("approve", {}, base, output, "", ids=("320-first",)) == 4
    assert runner.run("check", {}, base, output, "") == 2
    assert storage.read(base) == before


@pytest.mark.parametrize("ids", [(), ("320-first",)])
def test_approval_checks_requested_browser(pipeline, ids):
    base, output = pipeline
    config = {"browser": "firefox"}
    assert runner.run("baseline", config, base, output, "") == 0
    original = storage.read(base)
    assert runner.run("check", config, base, output, "new") == 1
    assert runner.run("approve", {"browser": "webkit"}, base, output, "", ids=ids) == 4
    assert storage.read(base) == original
    assert not (base.parent / "approved.history").exists()
    # Omit the requested browser to infer it from the two matching snapshots.
    assert runner.run("approve", config if ids else {}, base, output, "", ids=ids) == 0


def test_output_cannot_use_reserved_history(pipeline):
    base, output = pipeline
    history = base.parent / "approved.history"
    assert runner.run("baseline", {}, base, history, "") == 2
    assert not base.exists()
    assert runner.run("baseline", {}, base, output, "") == 0
    original = storage.read(base)
    for reserved in (history, history / "nested"):
        assert runner.run("check", {}, base, reserved, "new") == 2
        assert runner.run("approve", {}, base, reserved, "") == 2
    assert not history.exists()
    assert runner.run("check", {}, base, output, "new") == 1
    assert runner.run("approve", {}, base, output, "") == 0
    archived = next(history.iterdir())
    assert storage.read(archived) == original
    # A prior version could have left an output marker beside archived snapshots.
    (history / ".akshar-run").touch()
    other = base.parent / "other"
    for action in ("scan", "demo", "check"):
        assert runner.run(action, {}, other, history, "") == 2
    assert runner.run("baseline", {}, archived / "nested", output, "") == 2
    assert storage.read(archived) == original


def test_approval_refuses_legacy_output_in_history(pipeline):
    base, output = pipeline
    history = base.parent / "approved.history"
    assert runner.run("baseline", {}, base, output, "") == 0
    original = storage.read(base)
    assert runner.run("check", {}, base, output, "new") == 1
    history.mkdir()
    (history / ".akshar-run").touch()
    assert runner.run("approve", {}, base, output, "") == 2
    assert storage.read(base) == original
    assert list(history.iterdir()) == [history / ".akshar-run"]
