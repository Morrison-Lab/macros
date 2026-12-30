#!/usr/bin/env python3
"""Check how citations/numeric-citations.lua prints citations and locators.

Each case is a citation and the text it must print, converted with the Pandoc
that Quarto bundles, citations/numeric-author.csl, and the filter before
citeproc, as on the sites. A control without the filter must print the plural
"Secs." for one section, so the test can fail (Morrison-Lab/gha#2686).

Run from the repository root: python3 tools/test_numeric_citations.py
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

CITATIONS = Path(__file__).resolve().parent.parent / "citations"
BIBLIOGRAPHY = [
    {"id": "k", "type": "book", "title": "First", "author": [{"family": "Hogg"}]},
    {"id": "j", "type": "book", "title": "Second", "author": [{"family": "James"}]},
]
CASES = [
    # Numbers and names.
    ("[@k]", "[1]"),
    ("@k", "Hogg [1]"),
    ("[@k; @j]", "[1], [2]"),
    ("[@k, Section 9.3]", "[1, Sec. 9.3]"),
    ("[@k, p. 33]", "[1, p. 33]"),
    ("[@k p. 33]", "[1, p. 33]"),
    ("[@k, pp. 449-450]", "[1, pp. 449\u2013450]"),
    ("[@k, pp. iv-vi]", "[1, pp. iv\u2013vi]"),
    ("@k [\u00a76.2-6.3]", "Hogg [1, Secs. 6.2\u20136.3]"),
    # A locator that citeproc would cut short stays inside the brackets.
    ("[@k, Section 9.3, p. 449]", "[1, Sec. 9.3, p. 449]"),
    ("@k [Section 9.3, p. 449]", "Hogg [1, Sec. 9.3, p. 449]"),
    ("[@k, Section 9.3, p. 449; @j, Section 2, p. 3]", "[1, Sec. 9.3, p. 449], [2, Sec. 2, p. 3]"),
    ("[@k, Chapter 12, p. 272]", "[1, Ch. 12, p. 272]"),
    ("[@k, Theorem 7.5, p. 501]", "[1, Theorem 7.5, p. 501]"),
    ("[@k, Appendix B]", "[1, Appendix B]"),
    ("[@k, Definitions 9.1, 9.4 and 9.5]", "[1, Definitions 9.1, 9.4 and 9.5]"),
    ('[@k, chap. "Matrix Cross-Products"]', "[1, Ch. \u201cMatrix Cross-Products\u201d]"),
    ("[@k, p. 68, 'cell-by-cell-counts' box]", "[1, p. 68, \u201ccell-by-cell-counts\u201d box]"),
    ('[@k, p. 68, "Feature Scaling"]', "[1, p. 68, \u201cFeature Scaling\u201d]"),
    # One number, then something else: the label stays singular.
    ("[@k, {Section 9.3, p. 449}]", "[1, Sec. 9.3, p. 449]"),
    ("[@k, {Sec. 9.3, p. 449}]", "[1, Sec. 9.3, p. 449]"),
    ("[@k, {Section\\ 9.3, p. 449}]", "[1, Sec. 9.3, p. 449]"),
    ("[@k, Section 9.3, pp. 449-450]", "[1, Sec. 9.3, pp. 449\u2013450]"),
    ("[@k, Section 9.3 (p. 449)]", "[1, Sec. 9.3 (p. 449)]"),
    ("[@k, Section IV, p. 67]", "[1, Sec. IV, p. 67]"),
    ("[@k, \u00a77.5, p. 163]", "[1, Sec. 7.5, p. 163]"),
    ("[@k, p. 449, footnote 2]", "[1, p. 449, footnote 2]"),
    ("[@k, Figure 2, p. 5]", "[1, Fig. 2, p. 5]"),
    ("[@k, Volume 2, Section 3]", "[1, Vol. 2, Section 3]"),
    ("[@k, Part 2, p. 5]", "[1, Pt. 2, p. 5]"),
    ("[@k, Paragraph 2, p. 5]", "[1, Para. 2, p. 5]"),
    ("[@k, \u00b62, p. 5]", "[1, Para. 2, p. 5]"),
    ("[@k, {Section 9.3, p. 449} on t tests]", "[1, Sec. 9.3, p. 449] on t tests"),
    ("[@k, p. 449 -- see the footnote]", "[1, p. 449\u2013see the footnote]"),
    ("[@k, p. 5 and Table 2]", "[1, p. 5 and Table 2]"),
    ("[@k, line 5, p. 9]", "[1, L. 5, p. 9]"),
    ("[@k, note 2, p. 9]", "[1, N. 2, p. 9]"),
    ("[@k, column 2, p. 9]", "[1, Col. 2, p. 9]"),
    ("[@k, folio 2, verso]", "[1, Fol. 2, verso]"),
    ("[@k, verse 2, book 1]", "[1, V. 2, book 1]"),
    ("[@k, issue 2, p. 9]", "[1, No. 2, p. 9]"),
    ("[@k, no. 2, p. 9]", "[1, No. 2, p. 9]"),
    ("[@k, book 2, p. 9]", "[1, Bk. 2, p. 9]"),
    ("[@k, opus 2, p. 9]", "[1, Op. 2, p. 9]"),
    ("[@k, s.v. 2, p. 9]", "[1, S.v. 2, p. 9]"),
    ("[@k, s.v. Likelihood]", "[1, S.v. Likelihood]"),
    ("[@k, Section A, p. 9]", "[1, Sec. A, p. 9]"),
    # A page number with no label, as citeproc reads one.
    ("[@k, 33]", "[1, p. 33]"),
    ("[@k, 33, footnote 2]", "[1, p. 33, footnote 2]"),
    ("[@k, 33-34]", "[1, pp. 33\u201334]"),
    ("[@k, iv]", "[1, p. iv]"),
    ("[@k, A1, note]", "[1, p. A1, note]"),
    ("[@k, {33}]", "[1, 33]"),
    # A label with no space after it.
    ("[@k, p.5]", "[1, p. 5]"),
    ("[@k, p.5-7]", "[1, pp. 5\u20137]"),
    ("[@k, Sec.9.3, p.5]", "[1, Sec. 9.3, p. 5]"),
    ("[@k, P.1, note]", "[1, p. P.1, note]"),
    ("[@k, v.3, n.2]", "[1, V. 3, n. 2]"),
    ("[@k, p. 3, v. 2]", "[1, p. 3, v. 2]"),
    ("[@k, eq.5, note]", "[1, eq.5, note]"),
    ("[@k, 2nd edition]", "[1, 2nd edition]"),
    # A locator that opens with a quotation mark, and words that are not a label.
    ('[@k, "p. 5, note"]', "[1, \u201cp. 5, note\u201d]"),
    ('[@k, "Section 9" of the preface]', "[1, \u201cSection 9\u201d of the preface]"),
    ("[@k, chapter on trees]", "[1, chapter on trees]"),
    ("[@k, mix of both]", "[1, mix of both]"),
    ("[@k, p. 33 2nd paragraph]", "[1, p. 33 2nd paragraph]"),
    ("[@k, p. 33, 2nd paragraph]", "[1, p. 33, 2nd paragraph]"),
    ("[@k, p. 33 5 lines up]", "[1, p. 33 5 lines up]"),
    ("[@k, part of the proof]", "[1, part of the proof]"),
    ("[@k, note that the sign differs]", "[1, note that the sign differs]"),
    # A range or a list: the label is plural.
    ("[@k, Section 1.1 -- 4.1]", "[1, Secs. 1.1\u20134.1]"),
    ("[@k, pp. 5 and 7-8, note]", "[1, pp. 5 and 7\u20138, note]"),
    ("[@k, pp. 5,6-9]", "[1, pp. 5,6\u20139]"),
    ("[@k, pp. 5 & 7]", "[1, pp. 5 & 7]"),
    ("[@k, pp. i, vi, note]", "[1, pp. i, vi, note]"),
    ("[@k, pp. i, iv-vi]", "[1, pp. i, iv\u2013vi]"),
    ("[@k, Section B.1, B.2]", "[1, Secs. B.1, B.2]"),
    ("[@k, Sections A and B]", "[1, Secs. A and B]"),
    ("[@k, \u00a7\u00a71.1, 4.1]", "[1, Secs. 1.1, 4.1]"),
    ("[@k, \u00b6\u00b6A and B]", "[1, Paras. A and B]"),
    ("[@k, \u00a7\u00a7A and B]", "[1, Secs. A and B]"),
    ("[@k, pp. 69--70, two-group formula]", "[1, pp. 69\u201370, two-group formula]"),
    ("[@k, pp. 69-70, two-group formula]", "[1, pp. 69\u201370, two-group formula]"),
    ("[@k, Sections 1.1, 4.1]", "[1, Secs. 1.1, 4.1]"),
    ("[@k, {Sections 1.1, 4.1, p. 5}]", "[1, Secs. 1.1, 4.1, p. 5]"),
    ("[@k, Section 1.1 and 4.1]", "[1, Secs. 1.1 and 4.1]"),
    ("[@k, Section 1.1 to 4.1]", "[1, Secs. 1.1 to 4.1]"),
    ("[@k, pp. iv, vi]", "[1, pp. iv, vi]"),
    # Text that is not a locator, or that citeproc cannot print in one.
    ("[@k, see {Section 9.3, p. 449}]", "[1], see {Section 9.3, p. 449}"),
    ("[@k, [p. 5]]", "[1], [p. 5]"),
    ("[@k, Theorem 2 \u2014 the converse]", "[1, Theorem 2 \u2014 the converse]"),
    ("[@k, Theorem 2 [here](https://example.org)]", "[1], Theorem 2 here"),
]


def render(sources, use_filter):
    with tempfile.TemporaryDirectory() as folder:
        bibliography = Path(folder, "references.json")
        bibliography.write_text(json.dumps(BIBLIOGRAPHY), encoding="utf-8")
        command = ["quarto", "pandoc", "--from=markdown", "--to=plain", "--wrap=none"]
        if use_filter:
            command.append(f"--lua-filter={CITATIONS / 'numeric-citations.lua'}")
        command += ["--citeproc", f"--csl={CITATIONS / 'numeric-author.csl'}",
                    f"--bibliography={bibliography}", "--metadata=suppress-bibliography:true"]
        run = subprocess.run(command, input="\n\n".join(sources), capture_output=True,
                             text=True, encoding="utf-8", check=True)
    return [text.replace("\u00a0", " ") for text in run.stdout.strip().split("\n\n")]


def main():
    sources = [source for source, _ in CASES]
    problems = [f"{source}: expected {expected!r}, printed {got!r}"
                for (source, expected), got in zip(CASES, render(sources, True), strict=True)
                if got != expected]
    control = render(["[@k, {Section 9.3, p. 449}]"], False)[0]
    if "Secs. 9.3" not in control:
        problems.append(f"control without the filter printed {control!r}: "
                        "citeproc may no longer need this part of the filter")
    for problem in problems:
        print(f"FAIL {problem}")
    print(f"{len(CASES)} citations checked, {len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
