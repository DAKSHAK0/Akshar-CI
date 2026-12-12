"""Command-line interface shared by the package and the legacy script."""

import argparse
import sys
from pathlib import Path

from .config import BROWSERS, IDENTIFIER, read_settings, validate_config

DEFAULT_PATH = Path("akshar.config.yml")
STARTER = """# Run akshar baseline, then akshar check.
# To test a page, uncomment the following lines and adjust the selector.
# base_url: http://localhost:3000
# components:
#   - name: checkout
#     selector: '#checkout'
#     route: /cart
browser: chromium
language: hi-IN
viewports: [320, 800]
baseline: out/baseline
output: out/check
checks:
  visibility: true
  overflow: true
  clipping: true
"""


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="akshar", description="Check Hindi rendering in web components"
    )
    parser.add_argument("--config", type=Path, help="YAML project configuration")
    commands = parser.add_subparsers(dest="action", required=True)
    descriptions = {
        "init": "Write a starter YAML configuration",
        "doctor": "Verify configuration and launch the selected browser",
        "demo": "Verify the 150 bundled fixtures and five injected differences",
        "scan": "Inspect a page or fixtures without an approved baseline",
        "baseline": "Record a new reference snapshot",
        "check": "Compare against a reference snapshot",
        "approve": "Approve candidate captures from a previous comparison",
        "report": "Print the local HTML report URL",
    }
    for action, description in descriptions.items():
        command = commands.add_parser(action, help=description, description=description)
        command.add_argument(
            "--config",
            type=Path,
            default=argparse.SUPPRESS,
            help="YAML file (default: akshar.config.yml)",
        )
        if action != "init":
            command.add_argument("--browser", choices=BROWSERS)
        if action in {"baseline", "check", "approve"}:
            command.add_argument("--baseline", type=Path, help="Reference directory")
        if action in {"baseline", "scan", "check", "demo", "report", "approve"}:
            command.add_argument("--out", type=Path, help="Report and candidate directory")
        if action in {"baseline", "check", "scan"}:
            command.add_argument("--css", type=Path, help="Stylesheet applied during capture")
        if action == "check":
            command.add_argument(
                "--inject", action="store_true", help="Apply demonstration defects"
            )
        if action == "scan":
            command.add_argument("url", nargs="?", help="Authorized URL or local HTML path")
        if action == "approve":
            command.add_argument(
                "--id",
                dest="ids",
                action="append",
                default=[],
                help="Fixture to approve (repeat for multiple fixtures)",
            )
    return parser


def _doctor(config: dict) -> int:
    from playwright.sync_api import Error, sync_playwright

    from .runner import launch

    try:
        with sync_playwright() as pw:
            browser = launch(pw, config)
            print(f"Configuration valid. {config['browser']} {browser.version} launched.")
            browser.close()
    except (Error, OSError, RuntimeError) as exc:
        print(f"Browser check failed: {exc}", file=sys.stderr)
        print(f"Try: python -m playwright install {config['browser']}", file=sys.stderr)
        return 3
    return 0


def _invalidate_failed_check(args: argparse.Namespace, raw: dict | None = None) -> None:
    """Revoke only the check target, using CLI, YAML and default precedence."""
    if args.action != "check":
        return
    from .runner import invalidate_check

    if args.out is not None:
        invalidate_check(args.out)
        return
    path = args.config or DEFAULT_PATH
    if raw is None:
        try:
            raw = read_settings(path) if path.is_file() else {}
        except (OSError, ValueError):
            raw = {}
    configured = raw.get("output")
    if isinstance(configured, str) and configured.strip() and "\0" not in configured:
        invalidate_check(path.absolute().parent / configured)
    else:
        invalidate_check(Path("out/check"))


def _recover_check_target(argv: list[str] | None) -> None:
    # argparse may reject --browser before it reaches --out. Parse only the
    # routing arguments, preserving the original error and exit status.
    route = argparse.ArgumentParser(add_help=False, exit_on_error=False)
    route.add_argument("action", nargs="?")
    route.add_argument("--config", type=Path, nargs="?")
    route.add_argument("--out", type=Path, nargs="?")
    args, _ = route.parse_known_args(argv)
    _invalidate_failed_check(args)


def main(argv: list[str] | None = None) -> int:
    parser = _parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        if exc.code == 2:
            _recover_check_target(argv)
        raise
    path = args.config
    raw: dict | None = None
    try:
        if args.action == "init":
            target = path or DEFAULT_PATH
            with target.open("x", encoding="utf-8") as stream:
                stream.write(STARTER)
            print(f"Created {target}")
            return 0
        if path is None and args.action != "demo" and DEFAULT_PATH.is_file():
            path = DEFAULT_PATH
        raw = read_settings(path)
        config = validate_config(raw, path, getattr(args, "url", None))
        if args.browser:
            config["browser"] = args.browser
        elif args.action == "approve" and "browser" not in raw:
            # An implicit capture default must not override the stored browser.
            config.pop("browser")
        if args.action == "doctor":
            return _doctor(config)
        if (args.action == "demo" or getattr(args, "inject", False)) and (
            "base_url" in config or "corpus" in config or config["viewports"] != [320, 800]
        ):
            raise ValueError("The injection suite requires the bundled fixtures at 320 and 800 px")
        baseline = getattr(args, "baseline", None) or Path(config.get("baseline", "out/baseline"))
        output = getattr(args, "out", None) or Path(config.get("output", "out/check"))
        if args.action in {"check", "approve", "scan", "demo"}:
            source, destination = baseline.resolve(), output.resolve()
            if source.is_relative_to(destination) or destination.is_relative_to(source):
                raise ValueError("Use separate, non-overlapping baseline and output directories")
        ids = tuple(getattr(args, "ids", ()))
        if any(not IDENTIFIER.fullmatch(key) for key in ids):
            raise ValueError("Invalid fixture ID")
        css = ""
        css_path = getattr(args, "css", None) or config.get("css")
        if args.action in {"check", "baseline", "scan"} and css_path:
            css = Path(css_path).read_text(encoding="utf-8")
    except (OSError, ValueError) as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        _invalidate_failed_check(args, raw)
        return 2

    from .runner import run

    return run(args.action, config, baseline, output, css, getattr(args, "inject", False), ids)
