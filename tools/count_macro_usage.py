#!/usr/bin/env python3
"""Count where each macro is used in the repositories that load macros.qmd.

Writes data/macro-usage.csv, one row per macro and repository (macros#417):

- lines: lines of text or math that use the macro;
- code_lines: lines of fenced or inline code that name it, such as an R chunk
  that prints LaTeX, where the backslash is often doubled;
- files: files with a line of either kind.

A macro with a short name can match something else in code
(`"\\n"` is a line break, not the macro n), so read code_lines as "look here",
not as a count of uses.
The census reads .qmd and .md files, skips copies of macros.qmd itself, and
skips HTML comments. It does not look inside submodules.

Usage:
    python3 tools/count_macro_usage.py --clones DIR [--ref origin/main]
        Count the repositories of data/consumers.csv that have `counted` set
        to yes and a clone at DIR/<name>. Rows of a repository with no clone
        there keep their earlier counts.
    python3 tools/count_macro_usage.py --clones DIR --command Phi
        Print where a command that is not one of our macros is used, such as
        a raw symbol that a macro should print. Writes no file.
    python3 tools/count_macro_usage.py --check
        Exit 1 if the file names a macro that macros.qmd no longer defines,
        or a repository that data/consumers.csv does not count.
"""
# check-one-function-per-file: allow-multiple
# One command-line script, run by path with "python3 -I" like gen_symbols.py;
# the functions are its steps, and only the self-test imports them.
import argparse
import csv
import io
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gen_symbols  # noqa: E402

BS = chr(92)
ROOT = Path(__file__).resolve().parent.parent
CONSUMERS = ROOT / "data" / "consumers.csv"
OUT = ROOT / "data" / "macro-usage.csv"
FIELDS = ["macro", "repository", "lines", "code_lines", "files"]
SUFFIXES = (".qmd", ".md")

COMMENT = re.compile(r"<!--.*?-->", re.S)
# A fence that opens a raw LaTeX block (```{=latex}) holds math, not code.
FENCE = re.compile(r"^\s*(?:>\s*)*(`{3,}|~{3,})(.*)$")
RAW_TEX = re.compile(r"^\s*\{=(?:tex|latex)\}")
INLINE_CODE = re.compile(r"(`+)(?!`)(.+?)(?<!`)\1(?!`)")
# In code a backslash is often doubled, so take every backslash before a name.
CODE_NAME = re.compile(re.escape(BS) + r"+([A-Za-z]+)")


def blank_comment(match):
    """Drop a comment but keep its line breaks, so lines stay apart."""
    return "\n" * match.group(0).count("\n")


def split_code(text):
    """Yield (text part, code part) for each line of a page."""
    fence = None
    raw = False
    for line in COMMENT.sub(blank_comment, text).split("\n"):
        m = FENCE.match(line)
        if fence is None and m and "`" not in m.group(2):
            fence, raw = m.group(1), bool(RAW_TEX.match(m.group(2)))
            yield "", ""
        elif fence is not None:
            closes = m and not m.group(2).strip() and m.group(1).startswith(fence)
            if closes:
                fence = None
                yield "", ""
            else:
                yield (line, "") if raw else ("", line)
        else:
            code = " ".join(c[1] for c in INLINE_CODE.findall(line))
            yield INLINE_CODE.sub(" ", line), code


def count_page(text):
    """Map each command name in a page to [text lines, code lines]."""
    counts = {}
    for prose, code in split_code(text):
        for name in set(gen_symbols.NAME.findall(prose)):
            counts.setdefault(name, [0, 0])[0] += 1
        for name in set(CODE_NAME.findall(code)):
            counts.setdefault(name, [0, 0])[1] += 1
    return counts


def read_pages(clone, ref, suffixes=SUFFIXES):
    """Yield the text of each page a clone has at ref."""
    listing = subprocess.run(
        ["git", "-C", str(clone), "ls-tree", "-r", "-z", ref],
        check=True, capture_output=True,
    ).stdout.decode()
    blobs = []
    for entry in filter(None, listing.split("\0")):
        meta, path = entry.split("\t", 1)
        mode, kind, sha = meta.split()
        wanted = path.endswith(suffixes) and Path(path).name != "macros.qmd"
        # 120000 is a symbolic link, whose content is another path.
        if kind == "blob" and mode != "120000" and wanted:
            blobs.append(sha)
    data = subprocess.run(
        ["git", "-C", str(clone), "cat-file", "--batch"],
        input="".join(f"{sha}\n" for sha in blobs).encode(),
        check=True, capture_output=True,
    ).stdout
    stream = io.BytesIO(data)
    for _ in blobs:
        size = int(stream.readline().split()[2])
        yield stream.read(size).decode("utf-8", errors="replace")
        stream.readline()


def count_clone(clone, ref, names):
    """Map each of names used in a clone to [lines, code lines, files]."""
    totals = {}
    for text in read_pages(clone, ref):
        for name, (lines, code_lines) in count_page(text).items():
            if name in names:
                total = totals.setdefault(name, [0, 0, 0])
                total[0] += lines
                total[1] += code_lines
                total[2] += 1
    return totals


def rows_for(repository, totals):
    """Turn one repository's totals into rows of the CSV file."""
    return [
        dict(zip(FIELDS, [BS + name, repository, *total]))
        for name, total in totals.items()
    ]


def read_csv(path):
    """Read a CSV file as a list of dictionaries, or [] if there is none."""
    if not path.exists():
        return []
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def render(rows):
    """Render rows as CSV text, sorted by macro and then repository."""
    out = io.StringIO()
    writer = csv.DictWriter(out, FIELDS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(sorted(rows, key=lambda r: (r["macro"], r["repository"])))
    return out.getvalue()


def problems(rows, names, counted):
    """List the rows that name a macro or a repository we do not have."""
    found = []
    for row in rows:
        if row["macro"][1:] not in names:
            found.append(
                f"{row['repository']} uses {row['macro']} on {row['lines']} lines, "
                "but macros.qmd does not define it. Keep the macro, or change those "
                "uses first")
        if row["repository"] not in counted:
            found.append(f"{row['repository']} is not counted in {CONSUMERS.name}")
    return sorted(set(found))


def main():
    parser = argparse.ArgumentParser(description="Count macro usage.")
    parser.add_argument("--clones", type=Path, help="folder that holds the clones")
    parser.add_argument("--ref", default="origin/main", help="commit to read")
    parser.add_argument("--command", help="count this command and write no file")
    parser.add_argument("--check", action="store_true", help="check the CSV file")
    args = parser.parse_args()

    names = set(gen_symbols.parse_definitions(
        gen_symbols.MACROS.read_text(encoding="utf-8")
    ))
    counted = [
        row["repository"] for row in read_csv(CONSUMERS) if row["counted"] == "yes"
    ]
    if args.check:
        found = problems(read_csv(OUT), names, counted)
        for problem in found:
            print(f"::error file=data/macro-usage.csv::{problem}. "
                  "Then run tools/count_macro_usage.py again.")
        return 1 if found else 0
    if args.clones is None:
        parser.error("give --clones or --check")

    if args.command:
        names = {args.command.lstrip(BS)}
    # Rows for a macro that is gone, or a repository no longer counted, go too.
    kept = [
        row for row in read_csv(OUT)
        if row["macro"][1:] in names and row["repository"] in counted
    ]
    for repository in counted:
        clone = args.clones / repository.split("/")[1]
        if not clone.exists():
            print(f"{repository}: no clone, so its earlier counts stay",
                  file=sys.stderr)
            continue
        rows = rows_for(repository, count_clone(clone, args.ref, names))
        kept = [row for row in kept if row["repository"] != repository] + rows
        print(f"{repository}: {len(rows)} macros", file=sys.stderr)
    text = render(kept)
    if args.command:
        print(text, end="")
    else:
        OUT.write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
