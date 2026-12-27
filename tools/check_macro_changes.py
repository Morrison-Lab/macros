#!/usr/bin/env python3
r"""Fail when a pull request breaks a macro that another repository uses.

A notes repository loads macros.qmd as a submodule, so a macro that is removed
here, or that takes a different number of arguments, breaks its pages at its
next pin bump, and nothing in this repository's own pages shows it (macros#418).

This compares macros.qmd at the base with the working copy, and looks up each
changed macro in the usage census (data/macro-usage.csv, macros#417) as the
base has it, so refreshing the census in the same pull request hides nothing.
An alias counts the arguments of the macro it stands for.

To make the change anyway, first change the uses in the repositories it names,
then add one line per macro to the pull request description, with a link to
that work:

    macro-change-ok: \oldname <link or reason>

Usage:
    PR_BODY="..." python3 tools/check_macro_changes.py --base HEAD^1
"""
# check-one-function-per-file: allow-multiple
# One command-line script, run by path; only the self-test imports its functions.
import argparse
import csv
import io
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gen_symbols  # noqa: E402

BS = chr(92)
USAGE = "data/macro-usage.csv"
ALLOWED = re.compile(
    r"^[ \t]*macro-change-ok:[ \t]*`?" + re.escape(BS) + r"([A-Za-z]+|[^A-Za-z\s])`?[ \t]+\S",
    re.M,
)


def read_at(ref, path):
    """Return a file's text at a commit; fail if the commit does not have it."""
    return subprocess.run(
        ["git", "-C", str(gen_symbols.ROOT), "show", f"{ref}:{path}"],
        check=True, capture_output=True,
    ).stdout.decode("utf-8")


def changed_macros(old, new):
    """Map each macro whose use must change to a phrase that says how."""
    changes = {}
    for name in old:
        if name not in new:
            changes[name] = "is removed"
            continue
        before = gen_symbols.shown_args(name, old)
        after = gen_symbols.shown_args(name, new)
        if before != after:
            changes[name] = f"takes {after} arguments instead of {before}"
    return changes


def uses(usage_text):
    """Map each macro in the census to its repositories and line counts."""
    found = {}
    for row in csv.DictReader(io.StringIO(usage_text)):
        lines = int(row["lines"])
        if lines:
            found.setdefault(row["macro"][1:], []).append(
                f"{row['repository']} ({lines} lines)")
    return found


def problems(changes, used, body):
    """List the changed macros that are in use and not allowed by the body."""
    allowed = set(ALLOWED.findall(body))
    return [
        f"{BS}{name} {how}, and these use it: {', '.join(used[name])}. "
        f"Change those uses first, then add 'macro-change-ok: {BS}{name} <link>' "
        "to the pull request description."
        for name, how in sorted(changes.items())
        if name in used and name not in allowed
    ]


def main():
    parser = argparse.ArgumentParser(description="Check changed macros.")
    parser.add_argument("--base", required=True, help="commit to compare with")
    args = parser.parse_args()
    old = gen_symbols.parse_definitions(read_at(args.base, "macros.qmd"))
    new = gen_symbols.parse_definitions(
        gen_symbols.MACROS.read_text(encoding="utf-8"))
    found = problems(
        changed_macros(old, new),
        uses(read_at(args.base, USAGE)),
        os.environ.get("PR_BODY", ""),
    )
    for problem in found:
        print(f"::error file=macros.qmd,title=check-macro-changes::{problem}")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
