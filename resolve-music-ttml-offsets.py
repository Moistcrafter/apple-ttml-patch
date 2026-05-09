#!/usr/bin/env python3
import argparse
import re
import subprocess
import sys


MUSIC_BIN = "/System/Applications/Music.app/Contents/MacOS/Music"


LINE_RE = re.compile(r"^([0-9a-f]{16})\t(.+)$")


def fail(message):
    print(f"resolve-music-ttml-offsets: {message}", file=sys.stderr)
    sys.exit(1)


def parse_otool(binary):
    try:
        output = subprocess.check_output(
            ["otool", "-tV", binary],
            text=True,
            stderr=subprocess.STDOUT,
        )
    except subprocess.CalledProcessError as exc:
        fail(exc.output.strip() or f"otool failed with exit {exc.returncode}")

    rows = []
    for line in output.splitlines():
        match = LINE_RE.match(line)
        if match:
            rows.append(
                {
                    "addr": int(match.group(1), 16),
                    "text": match.group(2),
                    "line": line,
                }
            )
    if not rows:
        fail(f"no instructions found in {binary}")
    return rows


def one(rows, predicate, label):
    matches = [row for row in rows if predicate(row)]
    if len(matches) != 1:
        fail(f"expected one {label}, found {len(matches)}")
    return matches[0]


def previous(rows, start_index, predicate, label, limit=160):
    low = max(0, start_index - limit)
    for index in range(start_index - 1, low - 1, -1):
        if predicate(rows[index]):
            return rows[index]
    fail(f"could not find previous {label}")


def next_row(rows, start_index, predicate, label, limit=160):
    high = min(len(rows), start_index + limit + 1)
    for index in range(start_index + 1, high):
        if predicate(rows[index]):
            return rows[index]
    fail(f"could not find next {label}")


def index_of(rows, target):
    for index, row in enumerate(rows):
        if row is target:
            return index
    fail("internal index lookup failed")


def resolve(rows):
    patches = {}

    ttml_dir = one(
        rows,
        lambda row: 'literal pool for: "/var/mobile/Media/ttml/"' in row["text"],
        "catalog TTML directory literal",
    )
    catalog_internal = previous(
        rows,
        index_of(rows, ttml_dir),
        lambda row: row["text"].startswith("cbz\tw20, "),
        "catalog internal-content branch",
    )
    patches["catalog internal-content branch"] = catalog_internal

    # This availability gate lives earlier than the TTML builder. The stable
    # shape is two boolean probes, then a TBZ that skips the available path. The
    # available path immediately seeds x24 with the authenticated Swift call
    # discriminator used later in the same function.
    catalog_index = index_of(rows, catalog_internal)
    availability_candidates = []
    for index, row in enumerate(rows[:catalog_index]):
        if not row["text"].startswith("tbz\tw0, #0x0, "):
            continue
        nearby = rows[index - 4 : index + 4]
        if not any(item["text"].startswith("tbnz\tw0, #0x0, ") for item in nearby):
            continue
        if not any(item["text"].startswith("movk\tx24, #0x48d8") for item in nearby):
            continue
        availability_candidates.append(row)
    if len(availability_candidates) != 1:
        fail(
            "expected one lyrics availability branch, "
            f"found {len(availability_candidates)}"
        )
    patches["lyrics availability branch"] = availability_candidates[0]

    defaults_matches = [
        row
        for row in rows[catalog_index:]
        if "literal pool symbol address: _OBJC_CLASS_$_NSUserDefaults" in row["text"]
    ]
    if not defaults_matches:
        fail("could not find NSUserDefaults class reference after TTML builder")
    defaults_class = defaults_matches[0]
    defaults_index = index_of(rows, defaults_class)
    custom_internal = previous(
        rows,
        defaults_index,
        lambda row: row["text"].startswith("cbz\tw20, "),
        "custom internal-content branch",
    )
    patches["custom internal-content branch"] = custom_internal

    custom_internal_index = index_of(rows, custom_internal)
    patches["custom lyrics kind branch"] = previous(
        rows,
        custom_internal_index,
        lambda row: row["text"].startswith("b.ne\t"),
        "custom lyrics kind branch",
    )

    use_synced = next_row(
        rows,
        defaults_index,
        lambda row: row["text"].startswith("cbz\tw24, "),
        "useSyncedTTML branch",
    )
    patches["useSyncedTTML branch"] = use_synced

    prefix_seed = next_row(
        rows,
        index_of(rows, use_synced),
        lambda row: row["text"].startswith("mov\tw0, #0x743c"),
        "'<tt ' prefix constant",
    )
    patches["custom lyrics prefix branch"] = next_row(
        rows,
        index_of(rows, prefix_seed),
        lambda row: row["text"].startswith("tbz\tw23, #0x0, "),
        "custom lyrics prefix branch",
    )

    return patches


def main():
    parser = argparse.ArgumentParser(
        description="Resolve Music.app TTML preview patch offsets from disassembly anchors."
    )
    parser.add_argument("--binary", default=MUSIC_BIN)
    parser.add_argument(
        "--format",
        choices=("lldb", "shell", "text"),
        default="lldb",
        help="output format",
    )
    args = parser.parse_args()

    patches = resolve(parse_otool(args.binary))
    ordered = [
        "lyrics availability branch",
        "custom lyrics kind branch",
        "catalog internal-content branch",
        "custom internal-content branch",
        "useSyncedTTML branch",
        "custom lyrics prefix branch",
    ]

    if args.format == "lldb":
        items = ", ".join(
            f"(0x{patches[name]['addr']:x}, {name!r})" for name in ordered
        )
        print(f"[{items}]")
    elif args.format == "shell":
        for name in ordered:
            print(f"0x{patches[name]['addr']:x}\t{name}")
    else:
        for name in ordered:
            row = patches[name]
            print(f"0x{row['addr']:x}  {name}: {row['text']}")


if __name__ == "__main__":
    main()
