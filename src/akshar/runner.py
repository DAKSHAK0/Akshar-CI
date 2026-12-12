"""Coordinate browser sessions, snapshot approval and atomic output publication."""

import html
import json
import os
import platform
import shutil
import sys
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from filelock import FileLock, Timeout
from playwright.sync_api import sync_playwright

from .compare import compare
from .render import FAULT_CSS, capture
from .reports import write_reports
from .storage import BaselineError, compatible, publish, read, seal


def launch(pw, config):
    name = config.get("browser", "chromium")
    if name == "chromium":
        return pw.chromium.launch(
            executable_path=os.environ.get("AKSHAR_CHROME"),
            chromium_sandbox=os.environ.get("AKSHAR_SANDBOX") == "1",
        )
    return getattr(pw, name).launch()


def snapshot(browser, folder, css, config):
    capture(browser, folder, css, config)
    index = json.loads((folder / "index.json").read_text())
    index.update(
        platform=platform.system(),
        architecture=platform.machine(),
        commit=os.environ.get("GITHUB_SHA", "local"),
    )
    (folder / "index.json").write_text(json.dumps(index))
    return seal(folder)


def emit(result, output, base, candidate):
    output.mkdir(parents=True, exist_ok=True)
    (output / "report.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    try:
        write_reports(result, output, base, candidate)
    except Exception:
        if not result.get("error"):
            raise
        (output / "report.html").write_text(
            "<!doctype html><title>Capture failed</title><p>"
            + html.escape(result["error"])
            + "</p>"
        )
    if result.get("error"):
        return
    print(
        f"{len(result['failures'])} failed / {result['total']} fixtures, {len(result['warnings'])} warnings"
    )


def demo(browser, stage, config):
    base = stage / "reference"
    ref = snapshot(browser, base, "", config)
    expected = {"320-heading-24", "320-button-01", "800-button-01", "320-label-16", "800-label-16"}
    if len(ref["cases"]) != 150:
        raise ValueError("Demo requires all 150 fixtures")
    success = True
    for name, css in [("control", ""), ("injected", FAULT_CSS)]:
        output = stage / name
        crops = output / "crops"
        result = compare(ref, snapshot(browser, crops, css, config), base, crops, config)
        emit(result, output, base, crops)
        failures = {f["id"]: f for f in result["failures"]}
        if not css:
            success = success and not failures
            continue
        success = (
            success
            and set(failures) == expected
            and all(f["changed_pixels"] for f in failures.values())
        )
        if success:
            wrap = failures["320-heading-24"]
            success = wrap["after"]["overflow"] and wrap["before"]["lines"] > wrap["after"]["lines"]
    return 0 if success else 1


INVALID_CHECK = ".akshar-invalid"
STALE_MESSAGE = "The last check failed configuration validation. Run check again."


def managed_output(output: Path) -> bool:
    marker = output / ".akshar-run"
    return not output.is_symlink() and not marker.is_symlink() and marker.is_file()


def invalidate_check(output: Path) -> None:
    """Preserve prior files but revoke approval until atomic publication replaces them."""
    output = output.absolute()
    try:
        if not managed_output(output):
            return
        with FileLock(str(output) + ".lock.tmp", timeout=0):
            if not managed_output(output) or not (output / "crops" / "index.json").is_file():
                return
            try:
                (output / INVALID_CHECK).touch(exist_ok=False)
            except FileExistsError:
                pass
            print(STALE_MESSAGE, file=sys.stderr)
    except (OSError, Timeout) as exc:
        print(f"Could not invalidate prior output at {output}: {exc}", file=sys.stderr)


def approve(base, output, stage, ids, browser=None):
    if not managed_output(output):
        raise BaselineError("Missing or invalid Akshar output marker. Run check again.")
    if os.path.lexists(output / INVALID_CHECK):
        raise BaselineError(STALE_MESSAGE)
    old = read(base)
    crops = output / "crops"
    candidate = read(crops)
    compatible(old, candidate)
    if browser is not None and browser != candidate.get("browser"):
        raise BaselineError(
            f"Requested {browser} approval for a {candidate.get('browser')} capture"
        )
    report = json.loads((output / "report.json").read_text())
    if (
        report.get("baseline_revision") != old["revision"]
        or report.get("environment", {}).get("revision") != candidate["revision"]
    ):
        raise BaselineError("Re-run check before approving this revision")
    if ids and (
        old["cases"].keys() != candidate["cases"].keys()
        or not set(ids) <= candidate["cases"].keys()
    ):
        raise BaselineError("Selective approval requires matching inventories and known IDs")
    selected = set(ids) if ids else set(candidate["cases"])
    updated = old if ids else candidate
    for key in updated["cases"]:
        source = crops if key in selected else base
        if key in selected:
            updated["cases"][key] = candidate["cases"][key]
        shutil.copyfile(source / f"{key}.png", stage / f"{key}.png")
    if ids:
        updated["partial_approval"] = {
            "ids": ids,
            "revision": candidate["revision"],
            "source": report["environment"],
        }
    (stage / "index.json").write_text(json.dumps(updated))
    seal(stage)


def execute(action, config, base, output, stage, css, inject, ids):
    if action == "approve":
        approve(base, output, stage, ids, config.get("browser"))
        return 0
    reference = read(base) if action == "check" else None
    with sync_playwright() as pw:
        browser = launch(pw, config)
        try:
            if action == "demo":
                return demo(browser, stage, config)
            if action == "baseline":
                snapshot(browser, stage, css, config)
                return 0
            crops = stage / "crops"
            current = snapshot(browser, crops, css + (FAULT_CSS if inject else ""), config)
        finally:
            browser.close()
    if reference:
        compatible(reference, current)
    source = base if reference else None
    result = compare(reference, current, source, crops, config)
    result["baseline_revision"] = reference["revision"] if reference else None
    emit(result, stage, source, crops)
    return int(bool(result["failures"]))


def inside_history(path: Path) -> bool:
    """Recognize another baseline's history even for scan and demo without --baseline."""
    for directory in (path, *path.parents):
        if (
            directory.suffix == ".history"
            and (directory.with_suffix("") / "index.sha256").is_file()
        ):
            return True
    return False


def run(
    action: str,
    config: dict,
    baseline: Path,
    output: Path,
    css: str,
    inject: bool = False,
    ids: tuple = (),
) -> int:
    baseline, output = baseline.absolute(), output.absolute()
    if action == "report":
        if os.path.lexists(output / INVALID_CHECK):
            print(STALE_MESSAGE, file=sys.stderr)
            return 2
        report = output / "report.html"
        if report.is_file():
            print(report.as_uri())
            return 0
        print("No report found", file=sys.stderr)
        return 2
    writing = action in ("baseline", "approve")
    if baseline.is_symlink() or output.is_symlink():
        print("Select separate baseline and output directories", file=sys.stderr)
        return 2
    baseline, output = baseline.resolve(), output.resolve()
    dest = baseline if writing else output
    history = baseline.parent / (baseline.name + ".history")
    if (
        baseline.is_relative_to(output)
        or output.is_relative_to(baseline)
        or output.is_relative_to(history)
        or inside_history(output)
        or (
            writing
            and (inside_history(baseline) or history.is_symlink() or managed_output(history))
        )
    ):
        print("Select separate baseline, history and output directories", file=sys.stderr)
        return 2
    try:
        with ExitStack() as stack:
            paths = {dest}
            if action in ("check", "approve"):
                paths.update((baseline, output))
            for path in sorted(paths):
                path.parent.mkdir(parents=True, exist_ok=True)
                stack.enter_context(FileLock(str(path) + ".lock.tmp", timeout=0))
            if action == "baseline" and dest.exists():
                print("Select a fresh baseline directory", file=sys.stderr)
                return 2
            if (
                not writing
                and dest.exists()
                and (not dest.is_dir() or (any(dest.iterdir()) and not managed_output(dest)))
            ):
                print("Select an empty directory or an Akshar output", file=sys.stderr)
                return 2
            with TemporaryDirectory(dir=dest.parent) as tmp:
                stage = Path(tmp) / "run"
                stage.mkdir()
                try:
                    code = execute(action, config, baseline, output, stage, css, inject, ids)
                except Exception as exc:
                    code = 4 if isinstance(exc, BaselineError) else 3
                    print(str(exc), file=sys.stderr)
                    if writing:
                        return code
                    if (stage / "crops").exists():
                        shutil.rmtree(stage / "crops")
                    emit(
                        dict(
                            error=str(exc),
                            total=0,
                            failures=[],
                            warnings=[],
                            passed=[],
                            environment={},
                            chromium="",
                        ),
                        stage,
                        None,
                        None,
                    )
                if not writing:
                    (stage / ".akshar-run").touch()
                archive = history / uuid4().hex if writing else Path(tmp) / "previous"
                publish(stage, dest, archive)
                return code
    except (Timeout, OSError, BaselineError) as exc:
        print(str(exc), file=sys.stderr)
        return 3
