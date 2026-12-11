"""Select a stable GitHub release without granting the verifier upload permission."""

import hashlib
import json
import os
import re
import subprocess
from pathlib import Path


def api(path):
    endpoint = f"repos/{os.environ['GITHUB_REPOSITORY']}/{path}"
    return json.loads(subprocess.check_output(["gh", "api", endpoint]))


def select_release(head, requested, fetch=api):
    if fetch("commits/main")["sha"] != head:
        raise ValueError("Run this workflow from current main")
    stable = r"v[0-9]+\.[0-9]+\.[0-9]+"
    if requested and not re.fullmatch(stable, requested):
        raise ValueError("Expected a stable version with v prefix")
    release = fetch("releases/tags/" + requested if requested else "releases/latest")
    tag = release["tag_name"]
    if (
        not re.fullmatch(stable, tag)
        or (requested and requested != tag)
        or release["draft"]
        or release["prerelease"]
        or release["author"]["login"] != "github-actions[bot]"
    ):
        raise ValueError("Expected a stable release created by GitHub Actions")
    ref = fetch("git/ref/tags/" + tag)["object"]
    sha = ref["sha"]
    if ref["type"] != "commit" or sha != release["target_commitish"]:
        raise ValueError("Release target and tag do not match")
    if sha != head and fetch(f"compare/{sha}...{head}")["merge_base_commit"]["sha"] != sha:
        raise ValueError("Release commit is outside main history")
    runs = fetch(f"actions/workflows/release.yml/runs?head_sha={sha}&status=success")
    if not any(
        run["head_sha"] == sha
        and run["conclusion"] == "success"
        and (run["event"], run["head_branch"])
        in {("push", f"publish/{tag}"), ("workflow_dispatch", "main")}
        for run in runs["workflow_runs"]
    ):
        raise ValueError("No successful release workflow for this revision")
    print(f"Verified {tag} at {sha} against main at {head}")
    return release


def download(release):
    tag = release["tag_name"]
    prefix = "akshar_ci-" + tag[1:]
    folder = Path("dist")
    folder.mkdir()
    for name in (prefix + "-py3-none-any.whl", prefix + ".tar.gz"):
        (asset,) = (a for a in release["assets"] if a["name"] == name)
        subprocess.run(["gh", "release", "download", tag, "-p", name, "-D", folder], check=True)
        digest = "sha256:" + hashlib.sha256((folder / name).read_bytes()).hexdigest()
        if digest != asset["digest"]:
            raise ValueError(f"Unexpected SHA-256 for {name}")
        print(name, digest)


if __name__ == "__main__":
    download(select_release(os.environ["GITHUB_SHA"], os.environ.get("RELEASE_TAG", "")))
