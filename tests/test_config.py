"""Exercise public CLI parsing separately from screenshot tests."""

import sys
from contextlib import nullcontext
from unittest.mock import Mock

import pytest

from akshar.cli import main
from akshar.config import load_config


@pytest.fixture
def runner(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    module = Mock()
    module.run.return_value = 1
    monkeypatch.setitem(sys.modules, "akshar.runner", module)
    return module


def test_init_preserves_existing_config(runner, tmp_path):
    assert main(["init"]) == 0
    path = tmp_path / "akshar.config.yml"
    path.write_text("browser: firefox")
    assert main(["init"]) == 2
    assert path.read_text() == "browser: firefox"
    assert main(["check"]) == 1
    assert runner.run.call_args.args[1]["browser"] == "firefox"
    assert main(["demo"]) == 1
    assert runner.run.call_args.args[1]["browser"] == "chromium"


def test_custom_paths_and_approval(runner, tmp_path):
    directory = tmp_path / "app"
    directory.mkdir()
    (directory / "index.html").write_text("<p>जाँचें</p>")
    (directory / "base.css").write_text("p{color:red}")
    config = directory / "settings.yml"
    config.write_text(
        "base_url: index.html\n"
        "components: [{name: label, selector: p, text: जाँचें}]\n"
        "css: base.css\nbaseline: refs\noutput: results\n"
    )
    assert main(["--config", str(config), "baseline", "--browser", "webkit"]) == 1
    _, options, base, out, css, _, _ = runner.run.call_args.args
    assert base == directory / "refs"
    assert out == directory / "results"
    assert css == "p{color:red}"
    assert options["base_url"] == (directory / "index.html").as_uri()
    assert options["browser"] == "webkit"
    assert main(["approve", "--config", str(config), "--id", "320-label"]) == 1
    assert runner.run.call_args.args[-1] == ("320-label",)
    assert main(["check", "--config", str(config), "--inject"]) == 2
    assert main(["approve", "--id", "../escape"]) == 2


def test_scan_and_check(runner, tmp_path):
    assert main(["scan", "http://localhost:3000"]) == 1
    config = runner.run.call_args.args[1]
    assert config["components"] == [{"name": "page", "selector": "body"}]
    (tmp_path / "sample.css").write_text("span{color:black}")
    assert main(["check", "--css", "sample.css", "--inject"]) == 1
    assert runner.run.call_args.args[4:6] == ("span{color:black}", True)
    assert main(["check", "--css", "missing.css"]) == 2


@pytest.mark.parametrize(
    "paths", [("ref", "ref"), ("ref", "ref/out"), ("candidate/crops", "candidate")]
)
def test_overlapping_directories_rejected(runner, paths):
    assert main(["check", "--baseline", paths[0], "--out", paths[1]]) == 2
    runner.run.assert_not_called()


@pytest.mark.parametrize(
    "data",
    [
        "[",
        "[]",
        "browser: chrome",
        "browser: webkit\nbrowser: firefox",
        "language: ''",
        "scale: .nan",
        "text_scale: 0",
        "viewports: [320, 320]",
        "viewports: [true]",
        "threshold: 256",
        "timeout: -3",
        "color_scheme: none",
        "base_url: 'https://user:pwd@example.org'",
        "base_url: 'javascript:example'",
        "base_url: missing.html",
        "corpus: missing.tsv",
        "checks: {overflow: 0}",
        "checks: {typo: true}",
        "typo: true",
        "components: []",
        "base_url: https://example.org\ncomponents: [{name: ../evil, selector: p}]",
        "base_url: https://example.org\ncomponents: [{name: a, selector: p, route: //evil}]",
        "base_url: https://example.org\ncomponents: [{name: a, selector: p, route: ../x}]",
        "base_url: https://example.org\ncomponents: [{name: a, selector: p, text: 12}]",
        "base_url: https://example.org\ncomponents: [{name: a, selector: p, other: 1}]",
        "base_url: https://example.org\ncomponents: [{name: a, selector: p, route: 0}]",
        "base_url: https://example.org\ncomponents: []",
    ],
)
def test_invalid_config(tmp_path, data):
    path = tmp_path / "invalid.yml"
    path.write_text(data)
    with pytest.raises(ValueError):
        load_config(path)


def test_doctor(runner, monkeypatch):
    import playwright.sync_api

    monkeypatch.setattr(playwright.sync_api, "sync_playwright", nullcontext)
    assert main(["doctor"]) == 0
    runner.launch.return_value.close.assert_called_once()
    runner.launch.side_effect = OSError("missing executable")
    assert main(["doctor"]) == 3


@pytest.mark.parametrize(
    "argv, target",
    [
        (["check", "--browser", "chromiun"], "out/check"),
        (["check", "--browser=bad", "--out", "result"], "result"),
        (["check", "--out=old", "--css"], "old"),
        (["check", "--browser", "oops", "--ou", "prior"], "prior"),
        (["check", "--unknown", "--out=new"], "new"),
        (["--config", "app/config.yml", "check", "--browser", "bad"], "app/result"),
        (["check", "--browser", "bad", "--config=app/config.yml"], "app/result"),
        (["check", "--config", "app/config.yml", "--out", "override", "--bad"], "override"),
        (["check", "--config", "missing.yml", "--browser", "bad", "--out=review"], "review"),
    ],
)
def test_parse_error_resolves_check_target(runner, tmp_path, argv, target):
    (tmp_path / "app").mkdir()
    (tmp_path / "app/config.yml").write_text("output: result\n")
    with pytest.raises(SystemExit) as error:
        main(argv)
    assert error.value.code == 2
    runner.invalidate_check.assert_called_once()
    assert runner.invalidate_check.call_args.args[0].absolute() == tmp_path / target
    runner.run.assert_not_called()


@pytest.mark.parametrize(
    "argv,code",
    [
        (["check", "--help"], 0),
        (["approve", "--out", "check", "--browser", "typo"], 2),
        (["scan", "check", "--bad"], 2),
        (["--config", "check", "baseline", "--bad"], 2),
    ],
)
def test_parser_does_not_revoke_unrelated_output(runner, argv, code):
    with pytest.raises(SystemExit) as error:
        main(argv)
    assert error.value.code == code
    runner.invalidate_check.assert_not_called()


def test_approval_browser_precedence(runner, tmp_path):
    assert main(["approve"]) == 1
    assert "browser" not in runner.run.call_args.args[1]
    config = tmp_path / "akshar.config.yml"
    config.write_text("browser: webkit\noutput: results\n")
    assert main(["approve"]) == 1
    assert runner.run.call_args.args[1]["browser"] == "webkit"
    assert main(["approve", "--browser", "firefox"]) == 1
    assert runner.run.call_args.args[1]["browser"] == "firefox"
    with pytest.raises(SystemExit):
        main(["check", "--browser", "bad"])
    runner.invalidate_check.assert_called_once_with(tmp_path / "results")
