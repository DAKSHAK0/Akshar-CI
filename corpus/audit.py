"""Offline checks for the source checkout's fixture inventories."""

import argparse
import csv
import hashlib
import json
import sys
import unicodedata
from pathlib import Path


def required_characters(path):
    chars = set()
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        columns = line.split("\t")
        if len(columns) != 2 or not all(c.strip() for c in columns):
            raise ValueError(f"Invalid corpus at row {n}")
        chars.update(columns[0].replace("\\n", ""))
    if not chars:
        raise ValueError("Empty corpus")
    return chars


def coverage(path, font_path):
    from fontTools.ttLib import TTFont

    chars = required_characters(path)
    with TTFont(font_path) as font:
        cmap = font.getBestCmap() or {}
        missing = sorted(
            c for c in chars if ord(c) not in cmap or not font.getGlyphID(cmap[ord(c)])
        )
    for char in missing:
        print(f"U+{ord(char):04X} {unicodedata.name(char, 'unnamed')}")
    print(f"{path}: {len(chars)} distinct characters, {len(missing)} unmapped")
    return int(bool(missing))


def literal(value):
    value = value.replace("\n", "\\n")
    return "'" + value if value.lstrip().startswith(("=", "+", "-", "@")) else value


def sheet(index, stream):
    raw = index.read_bytes()
    data = json.loads(raw)
    digest = hashlib.sha256(raw).hexdigest()
    writer = csv.writer(stream, delimiter="\t", lineterminator="\n")
    writer.writerow(
        [
            "index_sha256",
            "image",
            "expected",
            "codepoints",
            "focus",
            "reviewer_id",
            "role",
            "date_utc",
            "verdict",
            "severity",
            "observation",
            "proposed_change",
        ]
    )
    for key, case in data["cases"].items():
        text = case["expected"]
        writer.writerow(
            [
                digest,
                literal(key + ".png"),
                literal(text),
                " ".join(f"U+{ord(c):04X}" for c in text),
                literal(case["feature"]),
                "",
                "",
                "",
                "pending",
                "",
                "",
                "",
            ]
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser("coverage")
    check.add_argument("corpus", type=Path)
    check.add_argument("font", type=Path)
    review = commands.add_parser("sheet")
    review.add_argument("index", type=Path)
    args = parser.parse_args()
    if args.command == "coverage":
        sys.exit(coverage(args.corpus, args.font))
    sheet(args.index, sys.stdout)
