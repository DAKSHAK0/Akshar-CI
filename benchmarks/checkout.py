"""Score the installed CLI against a small, independently labelled Hindi checkout."""

import argparse
import hashlib
import json
import platform
import subprocess
import tempfile
import time
from pathlib import Path

import psutil

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "checkout"
CASES = {
    f"{width}-{name}"
    for name in ("checkout-title", "delivery", "pay", "book", "total")
    for width in (320, 800)
}
# Independent labels for regression.css. Never infer expected results from screenshots.
BROKEN = {"320-checkout-title", "320-delivery", "800-delivery", "320-pay", "800-pay"}


def measure(command: list[str], cwd: Path) -> dict:
    """Sample the RSS of the CLI and its descendants until it exits."""
    peak = 0
    started = time.perf_counter()
    with subprocess.Popen(command, cwd=cwd, stdout=subprocess.DEVNULL) as process:
        parent = psutil.Process(process.pid)
        while process.poll() is None:
            try:
                family = [parent, *parent.children(recursive=True)]
            except psutil.NoSuchProcess:
                break
            rss = 0
            for member in family:
                try:
                    rss += member.memory_info().rss
                except psutil.NoSuchProcess:
                    continue
            peak = max(peak, rss)
            time.sleep(0.05)
        code = process.wait()
    if code not in (0, 1):
        raise RuntimeError(f"CLI exited with status {code} for {command}")
    return {
        "seconds": round(time.perf_counter() - started, 3),
        "sampled_peak_rss_mib": round(peak / 2**20, 2),
        "exit": code,
    }


def score(trials: list[dict]) -> dict:
    tp = fp = tn = fn = 0
    for trial in trials:
        expected = BROKEN if trial["suite"] == "regression" else set()
        observed = set(trial["failed"])
        tp += len(expected & observed)
        fp += len(observed - expected)
        tn += len(CASES - expected - observed)
        fn += len(expected - observed)
    return {
        "true_positives": tp,
        "true_negatives": tn,
        "false_positives": fp,
        "false_negatives": fn,
        "precision": tp / (tp + fp) if tp + fp else None,
        "recall": tp / (tp + fn),
        "false_positive_rate": fp / (fp + tn),
        "false_negative_rate": fn / (tp + fn),
        "accuracy": (tp + tn) / (tp + fp + tn + fn),
    }


def benchmark(browser: str, repeats: int, root: Path) -> dict:
    options = [
        "--config",
        str(EXAMPLE / "akshar.yml"),
        "--browser",
        browser,
        "--baseline",
        "approved",
    ]
    baseline = measure(["akshar", "baseline", *options], root)
    if baseline["exit"]:
        raise RuntimeError("Could not create checkout baseline")
    manifest = json.loads((root / "approved" / "index.json").read_text())
    if set(manifest["cases"]) != CASES:
        raise RuntimeError("Baseline inventory differs from the labelled dataset")
    trials = []
    stable = {}
    for suite, extra in (
        ("clean", []),
        ("regression", ["--css", str(EXAMPLE / "regression.css")]),
    ):
        fingerprints = set()
        for iteration in range(repeats):
            output = root / f"{suite}-{iteration}"
            run = measure(
                ["akshar", "check", *options, "--out", str(output), *extra], root
            )
            result = json.loads((output / "report.json").read_text())
            if result.get("error") or result["total"] != len(CASES):
                raise RuntimeError("Incomplete comparison")
            failed = sorted(row["id"] for row in result["failures"])
            if not set(failed) <= CASES or run["exit"] != int(bool(failed)):
                raise RuntimeError("Inconsistent CLI status or unknown case ID")
            hashes = tuple(
                hashlib.sha256((output / "crops" / f"{key}.png").read_bytes()).digest()
                for key in sorted(CASES)
            )
            fingerprints.add((tuple(failed), hashes))
            trials.append({"suite": suite, "failed": failed, **run})
        stable[suite] = len(fingerprints) == 1 if repeats > 1 else None
    return {
        "browser": browser,
        "version": manifest.get("chromium"),
        "platform": platform.system(),
        "architecture": platform.machine(),
        "baseline": baseline,
        "stable_crops_and_failures": stable,
        "trials": trials,
        **score(trials),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--browser", choices=("chromium", "firefox", "webkit"), default="chromium"
    )
    parser.add_argument("--repeats", type=int, default=3)
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error("--repeats must be positive")
    with tempfile.TemporaryDirectory() as directory:
        result = benchmark(args.browser, args.repeats, Path(directory))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
