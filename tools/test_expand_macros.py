#!/usr/bin/env python3
"""Check that expand-macros.lua lets Pandoc convert the lab macros in EPUB and Word.

A book or website that loads macros.qmd only through include-in-header gives
Pandoc no macro definitions for EPUB and Word, so each formula prints as raw
TeX with a "Could not convert TeX math" warning. This script converts a small
page that does NOT include macros.qmd, using the Pandoc that Quarto bundles:

- control: EPUB (MathML) with no filter must warn, so the test can fail;
- EPUB (MathML) and Word with expand-macros.lua and docx-vecf.lua must give
  no conversion warning;
- in EPUB, the MathML keeps the hat of \\hse (texmath drops the argument of
  `\\mathop{\\widehat{...}}\\nolimits`, so the filter rewrites it), and \\vbeta
  keeps its tilde under the letter.

Run from the repository root: python3 tools/test_expand_macros.py
"""
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILTERS = [ROOT / "expand-macros.lua", ROOT / "docx-vecf.lua"]

PAGE = r"""
$X \dist \Normal\paren{\mu, \sigma^2}$

$\hb = \inv{\mX' \mX} \mX' \vy$

$\hse{\hb} = \hs \sqrt{\inv{\mX' \mX}}$

$$
\score(\th) = \deriv{\th} \llik(\th)
$$

$\vbeta^\top \vx_i$
"""


def convert(fmt, out, filters):
    args = ["quarto", "pandoc", "-f", "markdown", "-t", fmt, "-o", str(out)]
    if fmt == "epub":
        args.append("--mathml")
    for f in filters:
        args += ["--lua-filter", str(f)]
    return subprocess.run(args, input=PAGE, capture_output=True, text=True, check=True).stderr


def epub_xhtml(path):
    with zipfile.ZipFile(path) as z:
        return "".join(
            z.read(name).decode("utf-8") for name in z.namelist() if name.endswith(".xhtml")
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
    if '<mi mathvariant="normal"></mi>' in xhtml:
        failures.append("EPUB: an operator came out empty (\\mathop argument dropped)")
    if ">se<" not in xhtml:
        failures.append("EPUB: the 'se' of \\hse is missing")
    if "<munder>" not in xhtml:
        failures.append("EPUB: no under-accent, so \\vbeta lost its tilde under the letter")

    if failures:
        for failure in failures:
            print("FAIL:", failure)
        return 1
    print("ok: expand-macros.lua expands the lab macros for EPUB and Word with no conversion warning")
    return 0


if __name__ == "__main__":
    sys.exit(main())
