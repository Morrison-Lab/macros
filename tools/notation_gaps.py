#!/usr/bin/env python3
"""Report where macros.qmd and notation-choices.qmd do not meet (macros#416).

Prints two Markdown lists:

- the sections of notation-choices.qmd that name no macro in inline code,
  so no row of the macro reference links to them;
- the macros that other repositories use most and no section names,
  so their rows in the macro reference link to no reasons.

A macro is covered when a section names it, or names another macro that
stands for the same symbol. The counts come from data/macro-usage.csv.
This is a report, not a check: many macros need no reasons.

Usage:
    python3 tools/notation_gaps.py [--min-lines N]
"""
# check-one-function-per-file: allow-multiple
# One command-line script, run by path with "python3 -I" like gen_symbols.py;
# the functions are its steps, and only the self-test imports them.
import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import count_macro_usage  # noqa: E402
import gen_symbols  # noqa: E402

PAGE = count_macro_usage.ROOT / "notation-choices.qmd"
# A heading with an id. The macro reference links to these only.
HEADING = re.compile(r"^#+\s+(.*?)\s*\{#([\w-]+)[^}]*\}\s*$", re.M)


def sections(text):
    """List (title, id, body) for each heading that has an id.

    A body runs to the next heading with an id, as in macros-table.qmd,
    so a subsection without one belongs to the section around it.
    """
    pieces = HEADING.split(text)[1:]
    return list(zip(pieces[0::3], pieces[1::3], pieces[2::3]))


def named_macros(body, names):
    """The macros that a section names in code."""
    counts = count_macro_usage.count_page(body)
    return {name for name, (_, code) in counts.items() if code and name in names}


def uncovered(defs, covered):
    """The macros that no section names, under any name for their symbol."""
    symbols = {gen_symbols.canonical(name, defs) for name in covered}
    return {
        name for name in defs if gen_symbols.canonical(name, defs) not in symbols
    }


def lines_used(rows):
    """Map each macro name to its lines of use, over all repositories."""
    totals = {}
    for row in rows:
        name = row["macro"][1:]
        totals[name] = totals.get(name, 0) + int(row["lines"])
    return totals


def report(page, defs, rows, min_lines):
    """The report, as Markdown."""
    named = [
        (title, anchor, named_macros(body, defs))
        for title, anchor, body in sections(page)
        if anchor != "references"
    ]
    silent = [(title, anchor) for title, anchor, macros in named if not macros]
    covered = set().union(*(macros for _, _, macros in named))

    totals = lines_used(rows)
    gaps = [
        (totals[name], name) for name in uncovered(defs, covered)
        if totals.get(name, 0) >= min_lines
    ]
    gaps.sort(key=lambda gap: (-gap[0], gap[1]))

    lines = [f"### Sections that name no macro ({len(silent)})", ""]
    lines += [f"- {title} (`#{anchor}`)" for title, anchor in silent]
    lines += [
        "",
        f"### Macros on {min_lines} or more lines that no section names ({len(gaps)})",
        "",
    ]
    lines += [
        f"- `{count_macro_usage.BS}{name}`: {count} lines" for count, name in gaps
    ]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="Report undocumented notation.")
    parser.add_argument(
        "--min-lines", type=int, default=100,
        help="leave out macros used on fewer lines (default: 100)")
    args = parser.parse_args()
    defs = gen_symbols.parse_definitions(
        gen_symbols.MACROS.read_text(encoding="utf-8"))
    rows = count_macro_usage.read_csv(count_macro_usage.OUT)
    print(report(PAGE.read_text(encoding="utf-8"), defs, rows, args.min_lines))


if __name__ == "__main__":
    main()
