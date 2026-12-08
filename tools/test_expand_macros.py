#!/usr/bin/env python3
"""Check that expand-macros.lua lets Pandoc convert the lab macros in EPUB and Word.

A book or website that loads macros.qmd only through include-in-header gives
Pandoc no macro definitions for EPUB and Word, so each formula prints as raw
TeX with a "Could not convert TeX math" warning. This script converts a small
page that does NOT include macros.qmd, using the Pandoc that Quarto bundles,
from the repository root with the filters given by bare file name (as the
demo page does):

- control: EPUB (MathML) with no filter must warn, so the test can fail;
- EPUB (MathML) and Word with expand-macros.lua and docx-vecf.lua must give
  no conversion warning;
- in EPUB, formula k starts with the number k, and the numbers must come out
  in order, one per formula, so each expansion lands on its own formula;
- a formula that ends in an escaped dollar, a % comment or a control space
  keeps working;
- \\hse keeps its "se" (texmath drops the argument of
  `\\mathop{\\widehat{...}}\\nolimits`, so the filter rewrites it), a plain
  `\\mathop{\\sum}\\limits` stays an operator, and \\vbeta keeps its tilde under
  the letter.

Run from the repository root: python3 tools/test_expand_macros.py
"""
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILTERS = ["expand-macros.lua", "docx-vecf.lua"]

FORMULAS = [
    r"1 + X \dist \Normal\paren{\mu, \sigma^2}",
    r"2 + \hb = \inv{\mX' \mX} \mX' \vy",
    r"3 + \hse{\hb} = \hs \sqrt{\inv{\mX' \mX}}",
    r"4 + \score(\th) = \deriv{\th} \llik(\th)",
    r"5 + \vbeta^\top \vx_i",
    "6 + 5\\$\n",
    "7 + \\E{X} % a comment\n",
    r"8 + \mathop{\sum}\limits_{i=1}^n x_i",
    "9 + \\E{X} a\\ \n",
    r"10 + \begin{aligned} a &= \tbinom{3}{2} \\ &= \dbinom{3}{1} \end{aligned}",
]

# Alternate inline and display math; a formula that spans lines is display.
PAGE = "\n\n".join(
    f"$${f}$$" if i % 2 or "\n" in f else f"${f}$" for i, f in enumerate(FORMULAS)
)


def convert(fmt, out, filters):
    args = ["quarto", "pandoc", "-f", "markdown", "-t", fmt, "-o", str(out)]
    if fmt == "epub":
        args.append("--mathml")
    for f in filters:
        args += ["--lua-filter", f]
    return subprocess.run(
        args, input=PAGE, capture_output=True, text=True, check=True, cwd=ROOT
    ).stderr


def epub_xhtml(path):
    with zipfile.ZipFile(path) as z:
        return "".join(
            z.read(name).decode("utf-8") for name in sorted(z.namelist()) if name.endswith(".xhtml")
        )


def main():
    failures = []
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        control_err = convert("epub", tmp / "control.epub", [])
        epub_err = convert("epub", tmp / "filtered.epub", FILTERS)
        docx_err = convert("docx", tmp / "filtered.docx", FILTERS)
        xhtml = epub_xhtml(tmp / "filtered.epub")

    if "Could not convert TeX math" not in control_err:
        failures.append("control: the unfiltered EPUB does not warn, so this test cannot fail")
    for name, err in (("EPUB", epub_err), ("Word", docx_err)):
        if "Could not convert" in err:
            failures.append(f"{name}: filtered run still has a conversion warning:\n{err}")

    maths = re.findall(r"<math\b.*?</math>", xhtml, flags=re.S)
    leading = [m.group(1) if (m := re.search(r"<mn>(\d+)</mn>", math)) else None for math in maths]
    expected = [str(k) for k in range(1, len(FORMULAS) + 1)]
    if leading != expected:
        failures.append(f"EPUB: formulas came out as {leading}, expected {expected} in order")
    else:
        by_number = dict(zip(expected, maths))
        if ">se<" not in by_number["3"]:
            failures.append("EPUB: the 'se' of \\hse is missing")
        if '<mi mathvariant="normal"></mi>' in xhtml:
            failures.append("EPUB: an operator came out empty (\\mathop argument dropped)")
        if "<munder>" not in by_number["5"]:
            failures.append("EPUB: \\vbeta lost its tilde under the letter")
        if "$" not in by_number["6"]:
            failures.append("EPUB: the escaped dollar of formula 6 is missing")
        if "𝔼" not in by_number["7"]:
            failures.append("EPUB: formula 7 (ending in a % comment) was not expanded")
        if "<mo>∑</mo>" not in by_number["8"]:
            failures.append("EPUB: \\mathop{\\sum}\\limits is no longer an operator")

    if failures:
        for failure in failures:
            print("FAIL:", failure)
        return 1
    print("ok: expand-macros.lua expands the lab macros for EPUB and Word with no conversion warning")
    return 0


if __name__ == "__main__":
    sys.exit(main())
