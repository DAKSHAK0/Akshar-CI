"""Snapshot integrity, immutable revision history, and per-run publication."""

import hashlib
import json
import re
from pathlib import Path
from uuid import uuid4

from PIL import Image


class BaselineError(ValueError):
    pass


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def seal(folder: Path) -> dict:
    path = folder / "index.json"
    index = json.loads(path.read_text())
    for key, row in index["cases"].items():
        if not re.fullmatch(r"[A-Za-z0-9_.-]+", key):
            raise ValueError("Invalid case ID")
        row["sha256"] = digest(folder / f"{key}.png")
    index["revision"] = uuid4().hex
    path.write_text(json.dumps(index, ensure_ascii=False, indent=2))
    (folder / "index.sha256").write_text(digest(path))
    return index


def read(folder: Path) -> dict:
    try:
        path = folder / "index.json"
        if folder.is_symlink() or path.is_symlink() or (folder / "index.sha256").is_symlink():
            raise BaselineError("Linked snapshot metadata")
        if digest(path) != (folder / "index.sha256").read_text():
            raise BaselineError("Snapshot manifest changed")
        snapshot = json.loads(path.read_text())
        if not re.fullmatch("[0-9a-f]{32}", snapshot["revision"]):
            raise BaselineError("Invalid revision")
        if not snapshot["cases"]:
            raise BaselineError("Empty snapshot")
        for key, row in snapshot["cases"].items():
            if not re.fullmatch(r"[A-Za-z0-9_.-]+", key):
                raise BaselineError("Invalid snapshot ID")
            if not isinstance(row["visible"], bool):
                raise BaselineError("Missing visibility data")
            png = folder / f"{key}.png"
            if png.is_symlink() or digest(png) != row["sha256"]:
                raise BaselineError(f"Snapshot image changed: {key}")
            with Image.open(png) as image:
                if image.format != "PNG":
                    raise BaselineError("Invalid crop format")
                image.verify()
        return snapshot
    except (OSError, KeyError, TypeError, AttributeError, ValueError) as exc:
        raise BaselineError(f"Invalid snapshot at {folder}: {exc}") from exc


def compatible(old: dict, new: dict) -> None:
    for key in (
        "browser",
        "chromium",
        "scale",
        "color_scheme",
        "language",
        "architecture",
        "platform",
    ):
        if old.get(key) != new.get(key):
            raise BaselineError(f"Incompatible snapshot setting: {key}")


def publish(stage: Path, destination: Path, archive: Path) -> None:
    """Publish a staged directory under the caller's exclusive lock."""
    if destination.exists():
        if archive.parent.is_symlink():
            raise BaselineError("Linked history folder")
        archive.parent.mkdir(parents=True, exist_ok=True)
        destination.rename(archive)
    try:
        stage.rename(destination)
    except OSError:
        if archive.exists():
            archive.rename(destination)
        raise
