"""Exercise the publication gate without a network connection or registry credentials."""

import hashlib
from pathlib import Path
from runpy import run_path

import pytest

verify = run_path(str(Path(__file__).resolve().parents[1] / ".github/scripts/verify_release.py"))


@pytest.fixture
def metadata():
    return {
        "commits/main": {"sha": "new"},
        "releases/latest": {
            "tag_name": "v1.1.0",
            "draft": False,
            "prerelease": False,
            "target_commitish": "old",
            "author": {"login": "github-actions[bot]"},
        },
        "git/ref/tags/v1.1.0": {"object": {"type": "commit", "sha": "old"}},
        "compare/old...new": {"merge_base_commit": {"sha": "old"}},
        "actions/workflows/release.yml/runs?head_sha=old&status=success": {
            "workflow_runs": [
                {
                    "event": "push",
                    "head_branch": "publish/v1.1.0",
                    "head_sha": "old",
                    "conclusion": "success",
                }
            ]
        },
    }


def test_later_main_accepts_verified_ancestor_and_explicit_tag(metadata):
    select = verify["select_release"]
    assert select("new", "", metadata.__getitem__)["tag_name"] == "v1.1.0"
    metadata["releases/tags/v1.1.0"] = metadata.pop("releases/latest")
    assert select("new", "v1.1.0", metadata.__getitem__)["target_commitish"] == "old"
    with pytest.raises(ValueError):
        select("new", "../invalid", metadata.__getitem__)


@pytest.mark.parametrize(
    "problem", ["stale", "draft", "prerelease", "author", "retag", "unrelated", "no-run"]
)
def test_unverified_releases_are_rejected(metadata, problem):
    release = metadata["releases/latest"]
    if problem == "stale":
        metadata["commits/main"]["sha"] = "newer"
    elif problem == "author":
        release["author"]["login"] = "someone"
    elif problem == "retag":
        metadata["git/ref/tags/v1.1.0"]["object"]["sha"] = "moved"
    elif problem == "unrelated":
        metadata["compare/old...new"]["merge_base_commit"]["sha"] = "unrelated"
    elif problem == "no-run":
        metadata["actions/workflows/release.yml/runs?head_sha=old&status=success"][
            "workflow_runs"
        ] = []
    else:
        release[problem] = True
    with pytest.raises(ValueError):
        verify["select_release"]("new", "", metadata.__getitem__)


@pytest.mark.parametrize("corrupt", [False, True])
def test_download_checks_both_digests(tmp_path, monkeypatch, corrupt):
    monkeypatch.chdir(tmp_path)

    def download(command, check):
        assert check
        name = command[command.index("-p") + 1]
        forged = corrupt and name.endswith(".tar.gz")
        (Path("dist") / name).write_bytes(b"other" if forged else b"package")

    monkeypatch.setattr("subprocess.run", download)
    release = {
        "tag_name": "v1.1.0",
        "assets": [
            {
                "name": "akshar_ci-1.1.0" + suffix,
                "digest": "sha256:" + hashlib.sha256(b"package").hexdigest(),
            }
            for suffix in ("-py3-none-any.whl", ".tar.gz")
        ],
    }
    if corrupt:
        with pytest.raises(ValueError, match="SHA-256"):
            verify["download"](release)
    else:
        verify["download"](release)
        assert len(list(Path("dist").iterdir())) == 2
