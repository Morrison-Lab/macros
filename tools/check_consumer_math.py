#!/usr/bin/env python3
"""Find math in other repositories that a change to macros.qmd would break.

A pull request here is otherwise tested only on this repository's own pages,
so a macro that stops working in a notes site is found when that site next
updates its copy (macros#418). This collects the math on the .qmd pages of
the public repositories in data/consumers.csv, typesets each expression with
mathjax-full against the old and the new macros, and fails on an expression
that only the new macros break.

It sees what MathJax rejects: an undefined macro, a wrong number of
arguments, unbalanced braces. It does not see a macro that prints something
else than before. An expression that fails with both versions, such as one
that uses a macro of its own page, is counted and not reported.

A change that has to break its uses for a while names the macro in the pull
request description, as for tools/check_macro_changes.py:

    macro-change-ok: \\oldname <link or reason>

Usage (mathjax-full must be resolvable, for example through NODE_PATH):
    python3 tools/check_consumer_math.py --base HEAD^1 --clones DIR
        Compare macros.qmd in the working tree with the one at HEAD^1, on
        the clones at DIR/<name>, read at --ref (default HEAD).
    python3 tools/check_consumer_math.py --clone-into DIR
        Clone those repositories into DIR first, each with its last commit.

No browser is used (CLAUDE.md, "Check math without a browser").
"""
# check-one-function-per-file: allow-multiple
# One command-line script, run by path; only the self-test imports its functions.
import argparse
import csv
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gen_symbols  # noqa: E402
from check_macro_changes import ALLOWED, read_at  # noqa: E402
from check_symbols_mathjax import JS, macro_table  # noqa: E402
from count_macro_usage import CONSUMERS, read_pages, split_code  # noqa: E402

DISPLAY = re.compile(r"(?<!\\)\$\$(.+?)(?<!\\)\$\$", re.S)
# Pandoc's rule: no space just inside the dollar signs, no digit after them,
# and no blank line in between.
INLINE = re.compile(r"(?<![\\$])\$(?![\s$])((?:[^$\n]|\n(?!\s*\n)|(?<=\\)\$)+?)(?<![\s\\])\$(?![\d$])")
SHOWN = 20


def public_consumers():
    """The public repositories whose pages the census counts."""
    with open(CONSUMERS, encoding="utf-8") as f:
        return [row["repository"] for row in csv.DictReader(f)
                if row["visibility"] == "public" and row["counted"] == "yes"]


def math_of(page):
    """The distinct math expressions of a page, as (TeX, is display) pairs."""
    text = "\n".join(prose for prose, _ in split_code(page))
    found = {(tex.strip(), True) for tex in DISPLAY.findall(text)}
    rest = DISPLAY.sub(" ", text)
    return found | {(tex, False) for tex in INLINE.findall(rest)}


def collect(clones, repositories, ref):
    """Map each expression to the repositories whose pages have it."""
    where = {}
    for repository in repositories:
        clone = Path(clones) / repository.split("/")[1]
        for page in read_pages(clone, ref, suffixes=(".qmd",)):
            for expression in math_of(page):
                where.setdefault(expression, set()).add(repository)
    return where


def start_typesetting(folder, defs, expressions):
    """Start MathJax on the expressions; it writes its rejections to a file."""
    folder.mkdir()
    (folder / "macros.json").write_text(json.dumps(macro_table(defs)), encoding="utf-8")
    (folder / "math.json").write_text(json.dumps(expressions), encoding="utf-8")
    return subprocess.Popen(
        ["node", str(JS), str(folder / "macros.json"), str(folder / "math.json"),
         str(folder / "failures.json")], stdout=subprocess.DEVNULL)


def failures(old, new, expressions):
    """What MathJax rejects with each version, as {index: message} pairs."""
    with tempfile.TemporaryDirectory() as tmp:
        folders = [Path(tmp) / "old", Path(tmp) / "new"]
        runs = [start_typesetting(folder, defs, expressions)
                for folder, defs in zip(folders, (old, new))]
        if any([run.wait() for run in runs]):
            sys.exit("MathJax did not run")
        return [json.loads((folder / "failures.json").read_text(encoding="utf-8"))
                for folder in folders]


def newly_broken(before, after, expressions, body):
    """Indices that only the new macros break, without the allowed macros' uses."""
    allowed = set(ALLOWED.findall(body))
    return [i for i in after if i not in before
            and not allowed & set(gen_symbols.NAME.findall(expressions[int(i)][0]))]


def main():
    parser = argparse.ArgumentParser(description="Check math in other repositories.")
    parser.add_argument("--base", help="commit whose macros.qmd to compare with")
    parser.add_argument("--clones", help="folder that holds the clones")
    parser.add_argument("--clone-into", metavar="DIR", help="clone the repositories here")
    parser.add_argument("--ref", default="HEAD", help="commit of each clone to read")
    args = parser.parse_args()
    repositories = public_consumers()
    if args.clone_into:
        for repository in repositories:
            subprocess.run(
                ["git", "clone", "-q", "--depth", "1", "--no-tags",
                 f"https://github.com/{repository}",
                 str(Path(args.clone_into) / repository.split("/")[1])], check=True)
        return 0
    if not (args.base and args.clones):
        parser.error("give --base and --clones, or --clone-into")
    where = collect(args.clones, repositories, args.ref)
    expressions = sorted(where)
    old = gen_symbols.parse_definitions(read_at(args.base, "macros.qmd"))
    new = gen_symbols.parse_definitions(gen_symbols.MACROS.read_text(encoding="utf-8"))
    before, after = failures(old, new, expressions)
    broken = newly_broken(before, after, expressions, os.environ.get("PR_BODY", ""))
    print(f"typeset {len(expressions)} expressions from {len(repositories)} repositories; "
          f"{len(before)} fail with the old macros, {len(broken)} only with the new ones")
    for i in broken[:SHOWN]:
        tex = " ".join(expressions[int(i)][0].split())
        sites = ", ".join(sorted(where[expressions[int(i)]]))
        print(f"::error file=macros.qmd,title=check-consumer-math::{after[i]} "
              f"in {sites}: {tex[:300]}")
    if len(broken) > SHOWN:
        print(f"...and {len(broken) - SHOWN} more")
    return 1 if broken else 0


if __name__ == "__main__":
    sys.exit(main())
