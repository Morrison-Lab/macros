#!/usr/bin/env python3
"""Check macros.qmd on the two LaTeX paths that the HTML build never touches.

1. Static guard: a name given to \\providecommand that LaTeX already defines
   is silently ignored (the #106 bug with \\sb). Typeset every such name under
   \\ifdefined in a minimal document and fail if any is already defined.
2. Brace guard: a \\providecommand, \\renewcommand, \\newcommand or \\def
   whose body ends in, or has a script after, a delimiter group must be
   wrapped in one brace pair.
3. Override guard: packages that redefine names after macros.qmd (hyperref,
   unicode-math) redefine some of its names, and macros-pdf-header.tex must
   put each one back (#484).
4. PDF render: render _tests/*.qmd to PDF through the include-in-header path
   and the include-shortcode path, fail on any LaTeX error, and check that
   macros whose meaning differs by path print what they should.

Set CHECK_LATEX_ENGINE (for example pdflatex) to override Quarto's pdf-engine.
"""
import os
import pathlib
import re
import subprocess
import sys
import unicodedata
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
PROVIDE = re.compile(r"^\\providecommand\*?\{\\([A-Za-z]+)\}", re.M)
DEFINED = re.compile(r"^\\(?:(?:provide|renew|new)command\*?\{|def)\\([A-Za-z]+)", re.M)

# (test document, strings its extracted text must contain)
EXPECTED = {
    "pdf-include-in-header": ["E[X+Y]", "X1,...,Xn"],
    "pdf-shortcode": ["E[X+Y]", "X1,...,Xn"],
    # Box-height tests: an exponent after an f form rises over a tall argument.
    # CTRLSTUCK is the control: an unbraced body must not rise.
    "fform-exponent": [
        "EFRISES",
        "VARRISES",
        "DEVRISES",
        "POPDEVEXPRISES",
        "PROBRISES",
        "SIGRISES",
        "DODDSRISES",
        "EXPFRISES",
        "NDISTRISES",
        "EPSPRISES",
        "INDICPRISES",
        "DODDSINVRISES",
        "DINVODDSRISES",
        "SQPREDERRRISES",
        "CTRLSTUCK",
    ],
    # An exponent after \setbuild and \setdiff rises over a tall argument.
    "set-notation-exponent": ["SETBUILDEXPRISES", "SETDIFFEXPRISES", "CTRLSTUCK"],
    "successor-exponent": ["SUCCEXPRISES", "CTRLSTUCK"],
    "fib-walk-exponent": ["FIBEXPRISES", "CTRLSTUCK"],
    # \treeheight and \treesize take scripts like the bare letters h and n;
    # two letters are the control.
    "tree-height-size": ["TREEHEIGHTSAMEWIDTH", "TREESIZESAMEWIDTH", "CTRLDIFFWIDTH"],
    "landau-exponent": ["BIGOEXPRISES", "LITTLEOEXPRISES", "ASYMUBEXPRISES", "CTRLSTUCK"],
    # An exponent after \modef rises over a tall argument.
    "mode-exponent": ["MODEFEXPRISES", "CTRLSTUCK"],
    # An exponent after either cause-specific hazard rises over a tall argument.
    "hazard-exponent": ["CSHAZEXPRISES", "COMPCSHAZEXPRISES", "CTRLSTUCK"],
    # An exponent after \classrulef rises over a tall argument, and
    # \classrule takes scripts like the letter c; an unbraced body is the control.
    "classrule-exponent": ["CLASSRULEFEXPRISES", "CLASSRULESAMEWIDTH", "CTRLSTUCK"],
    # The plus sign of \pinvp rises over a tall argument, and \pinv takes
    # scripts after its plus sign; a plus sign after \paren is the control.
    "pinv-exponent": ["PINVPRISES", "PINVSCRIPTSPRINTED", "CTRLSTUCK"],
    # \FPR, \FNR and \PPV take a subscript and an exponent like the same
    # letters in \mathrm; a two-letter form is the control.
    "classification-rates": ["FPRSAMEWIDTH", "FNRSAMEWIDTH", "PPVSAMEWIDTH", "CTRLDIFFWIDTH"],
    # An exponent after the set-description f forms, \colspace and \nullityf rises over
    # a tall argument, and the role letters compile with scripts.
    "set-descriptions-exponent": [
        "SETTESTEXPRISES",
        "SETRULEEXPRISES",
        "COLSPACEEXPRISES",
        "NULLITYEXPRISES",
        "SCRIPTSCOMPILE",
        "CTRLSTUCK",
    ],
    # An exponent after \ball rises over a tall argument, and the radius
    # subscript adds width; a body without the radius is the control.
    "ball-exponent": ["BALLEXPRISES", "BALLRADIUSPRINTED", "CTRLSTUCK", "RADIUSCTRLMISSING"],
    # An exponent after a functional, an estimating function or a penalty function
    # rises over a tall argument, and the inclusion probability prints its
    # subscript; an unbraced body is the control.
    "estimator-symbols-exponent": [
        "FUNCTIONALEXPRISES", "ESTFNEXPRISES", "PENFNEXPRISES", "INCLSUBPRINTED", "CTRLSTUCK",
    ],
    # \stdgaussquantile prints z with the level as a subscript, and an exponent
    # sits after the whole quantile; an unbraced body is the control.
    "stdgaussquantile-exponent": ["SGQPRINTS", "SGQEXPAFTER", "CTRLEXPSTACKED"],
    # An exponent after a recurring-term color rises over a tall argument,
    # and the color does not change the width; a singly braced body is the control.
    "term-colors": ["TERMAEXPRISES", "TERMBSUBPRINTED", "TERMCSAMEWIDTH", "CTRLSTUCK"],
    # The same for the 19 named colors (\red, \blue and the rest): each must
    # rise and keep its width, and the page counts the ones that do.
    "named-colors": ["NAMEDRISES19", "NAMEDSAMEWIDTH19", "CTRLSTUCK"],
    # The eleven names that other packages redefine print what macros.qmd says.
    "header-overrides": ["HEADERNAMES11", "\u0151\u0142\u00df\u00fe\u011b", "CTRLDIFFWIDTH"],
    # Compiles with bbm loaded: the distribution-function macros print lowercase
    # blackboard letters through \mathbbm. A LaTeX error fails the render.
    "kl-surprisal-check": ["KLSURPRISALOK"],
    # pdftotext puts a hat after its letter and may reorder scripts, and NFKD
    # folds a script letter to its plain letter, so these strings pin which
    # macro prints which letter, not the script or subscript position.
    # EXPRISES is printed by a box-height test in the page: an exponent after
    # \meanfnoff must rise over a tall argument (the macros#147 brace rule).
    "distribution-models": [
        "EXPRISES",
        "DMEMP,",
        "DFAMSUBP2lin",
        "EDMEMP̂",
        "PFAMY,",
        "PFAMSUBY2lin",
        "MEANSUBμ2P",
        "MEANAPPμP̂(x)2",
        "MEANTRUEμP(x)",
        "MEANTALLμab",
        "GROWTHRISES",
        "VCRISES",
        "GROWTH\u03a0Y,",
        "GROWTHAPP\u03a0Y(2n)2",
        "POSCLASS+21",
        "NEGCLASS\u221221",
        "NTPn2T+",
        "NFPn2F+",
        "NFNn2F\u2212",
        "NTNn2T\u2212",
    ],
}


def static_guard():
    names = sorted(set(PROVIDE.findall((ROOT / "macros.qmd").read_text())))
    lines = [
        r"\documentclass{article}",
        r"\usepackage{amsmath,amssymb}",
        r"\begin{document}",
    ]
    for name in names:
        lines.append(
            r"\ifdefined\%s\typeout{ALREADY-DEFINED %s}\fi" % (name, name)
        )
    lines.append(r"\end{document}")
    with tempfile.TemporaryDirectory() as tmp:
        tex = pathlib.Path(tmp) / "guard.tex"
        tex.write_text("\n".join(lines))
        engine = "pdflatex"
        res = subprocess.run(
            [engine, "-interaction=nonstopmode", "guard.tex"],
            cwd=tmp, capture_output=True, text=True,
        )
    out = res.stdout
    # A broken TeX install would print no ALREADY-DEFINED lines either,
    # so insist that the guard document compiled before trusting an empty list.
    if res.returncode != 0 or "Transcript written" not in out:
        print("static guard: FAIL, the guard document did not compile")
        print(out[-2000:])
        return False
    bad = re.findall(r"ALREADY-DEFINED (\w+)", out)
    print(f"static guard: {len(names)} \\providecommand names checked")
    for name in bad:
        print(f"  FAIL \\{name} is already defined, so \\providecommand does nothing")
    return not bad


# Supported: \providecommand, \renewcommand, \newcommand, \def, \gdef and
# \DeclareRobustCommand, anywhere on a line, with the body brace on a later line.
DEFINITION_HEAD = re.compile(
    r"(?<!\\)\\(?:providecommand|renewcommand|newcommand|def|gdef|DeclareRobustCommand)"
    r"\*?\s*(?:\{(\\[A-Za-z]+)\}|(\\[A-Za-z]+))"
    r"(?:\s*\[[^\]]*\])*(?:#\d)*\s*(?=\{)"
)
# xparse definitions have another argument syntax, which the guard does not read.
UNSUPPORTED = re.compile(
    r"\\(?:New|Provide|Declare|NewExpandable)DocumentCommand\b"
)
# Floors against a parse that finds nothing: macros.qmd had 9 delimiter macros
# and 1490 definitions when the guard was written.
MIN_DELIMITER_MACROS = 9
MIN_DEFINITIONS = 400
SCRIPT_STARTS = "^_'"
HAT = "̂"  # combining circumflex, which pdftotext emits for a hat accent
# An even run of backslashes before % leaves the % a real comment start.
COMMENT = re.compile(r"(?<!\\)((?:\\\\)*)%.*$", re.M)


def group_end(text, start):
    """Index of the brace that closes the one opened at text[start].

    A backslash escapes the next character, so \\{ and \\} do not count.
    """
    depth = 0
    i = start
    while i < len(text):
        if text[i] == "\\":
            i += 2
            continue
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return -1


def top_level_groups(body):
    """(start, end) of each brace group at depth 0 of body, in order."""
    groups = []
    i = 0
    while i < len(body):
        if body[i] == "\\":
            i += 2
        elif body[i] == "{":
            end = group_end(body, i)
            if end < 0:
                raise ValueError(f"unclosed brace in {body!r}")
            groups.append((i, end))
            i = end + 1
        else:
            i += 1
    return groups


def definitions(text):
    """(name, body) of each definition in text, comments removed."""
    text = COMMENT.sub(r"\1", text)
    found = []
    for m in DEFINITION_HEAD.finditer(text):
        start = m.end()
        end = group_end(text, start)
        if end < 0:
            raise ValueError(f"unclosed definition body at {text[start:start + 40]!r}")
        found.append((m.group(1) or m.group(2), text[start + 1 : end]))
    return found


def delimiter_macros(text):
    """Names of the macros whose body ends in \\mathclose{}."""
    return {
        name for name, body in definitions(text)
        if body.rstrip().endswith(r"\mathclose{}")
    }


def script_after_delimiter(body, tail):
    """True if a script follows a delimiter group at any depth of body."""
    for start, end in top_level_groups(body):
        after = body[end + 1 :].lstrip()
        if tail.search(body[:start]) and after and after[0] in SCRIPT_STARTS:
            return True
        if script_after_delimiter(body[start + 1 : end], tail):
            return True
    return False


def unbraced_delimiter_body(body, delimiters):
    """True if body is a bare delimiter alias, ends in an unwrapped delimiter group,
    or has a script right after a delimiter group at any depth.
    """
    names = "|".join(re.escape(d[1:]) for d in delimiters)
    tail = re.compile(r"\\(?:" + names + r")\s*$")
    body = body.strip()
    if re.fullmatch(r"\\(?:" + names + ")", body):
        return True
    ends = any(
        tail.search(body[:start]) and not body[end + 1 :]
        for start, end in top_level_groups(body)
    )
    return ends or script_after_delimiter(body, tail)


def unbraced_definitions(text, delimiters):
    """Names of definitions in text with an unbraced delimiter-ending body."""
    return [
        name for name, body in definitions(text)
        if unbraced_delimiter_body(body, delimiters)
    ]


# Definitions the guard must flag, and ones it must leave alone.
GUARD_PRELUDE = (
    "\\providecommand{\\paren}[1]{\\mathopen{}\\left(#1\\right)\\mathclose{}}\n"
    "\\providecommand{\\norm}[1]{\\mathopen{}\\left\\|#1\\right\\|\\mathclose{}}\n"
    "\\providecommand{\\angb}[1]{\\mathopen{}\\left\\langle#1\\right\\rangle\\mathclose{} }\n"
)
GUARD_SHOULD_FLAG = [
    r"\providecommand{\a}[1]{\P\paren{#1}}",
    r"\providecommand{\a}[1]{{\oddst}'\paren{#1}}",
    r"\renewcommand{\a}[1]{\operatorname{exp}\paren{#1}}",
    r"\newcommand{\a}[1]{\P\paren{\foo{#1_{i}}}}",
    r"\def\a{\frac{-1}{2}\paren{x}}",
    r"\providecommand{\a}[1]{\P\norm{#1}}",
    "  \\providecommand{\\a}[1]{\\P\\paren{#1}}  % trailing comment",
    "\\providecommand{\\a}[1]{\n  \\P\\paren{#1}\n}",
    r"\providecommand{\a}[1]{\P\paren{\{}}",
    r"\providecommand{\a}[1]{{\oddst}'\paren{#1}^2}",
    r"\newcommand{\a}[2][x]{\P\paren{#1}}",
    r"\providecommand{\a}[1]{\P\paren{#1}} \\% comment with an open {",
    r"\providecommand{\a}[1]{\P\paren{\%}} % comment",
    r"\providecommand{\a}[1]{{\P\paren{#1}^2}}",
    r"\providecommand{\a}[1]{{\P\paren{#1}'}}",
    "\\providecommand{\\a}[1]{\\P \\\\% {\n  \\paren{#1}}",
    "\\providecommand{\\a}[1]\n{\\P\\paren{#1}}",
    r"\def\b{x} \def\a{\P\paren{#1}}",
    r"\gdef\a#1{\P\paren{#1}}",
    r"\def\a{\norm}",
    r"\providecommand{\a}[1]{{\frac{\paren{x}^2}{y}}}",
    r"\providecommand{\a}[1]{\frac{\paren{x}^2}{y}}",
    r"\providecommand{\a}[1]{\P\paren{#1}_{i}}",
    r"\providecommand{\a}[1]{\P\paren{#1} ^2}",
    r"\providecommand{\a}[1]{\P\paren{#1} }",
    r"\DeclareRobustCommand{\a}[1]{\P\paren{#1}}",
    r"\newcommand*{\a}[1]{\P\paren{#1}}",
    r"\providecommand{\a}[1]{\{\P\paren{#1}}",
    r"\providecommand{\a}[1]{\P\angb{#1}}",
    r"\providecommand{\a}[1]{\P\paren {#1}}",
]
GUARD_SHOULD_PASS = [
    r"\providecommand{\a}[1]{{\P\paren{#1}}}",
    r"\providecommand{\a}[1]{{\paren{#1}}^{-1}}",
    "\\providecommand{\\a}[1]{{\n  \\P\\paren{#1}\n}}",
    r"\providecommand{\a}[1]{{\P \paren{\{}}}",
    r"\def\a{{\frac{-1}{2}\paren{x}}}",
    r"\providecommand{\a}[1]{\paren{#1} + 1}",
    r"\providecommand{\a}[1]{{\P\paren{#1}}} % comment with an open {",
    r"\providecommand{\a}[1]{{\P \paren{\%}}}",
    r"\providecommand{\a}[1]{{\frac{\paren{#1}}{2}}}",
    r"\\def\a{\P\paren{#1}}",
    r"\providecommand{\a}[1]{{\P\paren{#1}}} %\providecommand{\b}[1]{\P\paren{#1}}",
]


def suspect_parse(delimiters, examined):
    """True if the parse found too little for a zero-unbraced result to mean anything."""
    return len(delimiters) < MIN_DELIMITER_MACROS or examined < MIN_DEFINITIONS


def unsupported_commands(text):
    """Definition commands in text that the guard cannot read."""
    return UNSUPPORTED.findall(COMMENT.sub(r"\1", text))


def guard_self_test():
    """The guard must flag each unbraced fixture and pass each braced one."""
    delimiters = delimiter_macros(GUARD_PRELUDE)
    flag = [d for d in GUARD_SHOULD_FLAG if not unbraced_definitions(d, delimiters)]
    wrong = [d for d in GUARD_SHOULD_PASS if unbraced_definitions(d, delimiters)]
    for d in flag:
        print(f"  FAIL guard missed {d!r}")
    for d in wrong:
        print(f"  FAIL guard flagged {d!r}")
    refusals = [
        label for label, held in [
            ("an empty parse passed the floors", not suspect_parse(set(), 0)),
            ("too few definitions passed the floors", not suspect_parse(
                set(range(MIN_DELIMITER_MACROS)), 0)),
            ("too few delimiter macros passed the floors", not suspect_parse(
                set(), MIN_DEFINITIONS)),
            ("a full parse failed the floors", suspect_parse(
                set(range(MIN_DELIMITER_MACROS)), MIN_DEFINITIONS)),
            ("xparse was not refused", not unsupported_commands(
                r"\NewDocumentCommand{\a}{m}{x}")),
            ("a commented xparse was refused", unsupported_commands(
                r"% \NewDocumentCommand{\a}{m}{x}")),
        ] if held
    ]
    for unclosed in (lambda: top_level_groups("{"), lambda: definitions(r"\def\a{x")):
        try:
            unclosed()
            refusals.append("an unclosed brace was not refused")
        except ValueError:
            pass
    for label in refusals:
        print(f"  FAIL {label}")
    return not (flag or wrong or refusals)


def brace_guard():
    """Fail on a definition that ends in a delimiter macro and is not braced.

    A script after \\mathclose{} attaches to the empty close atom and does not
    rise over a tall argument (macros#147), so one brace pair must wrap such a
    body. The delimiter macros are the ones macros.qmd defines with a body that
    ends in \\mathclose{}. A script written directly after a delimiter group is
    the same defect.
    """
    text = (ROOT / "macros.qmd").read_text()
    delimiters = delimiter_macros(text)
    bad = unbraced_definitions(text, delimiters)
    examined = len(definitions(text))
    print(
        f"brace guard: {len(bad)} unbraced delimiter-ending definitions "
        f"({len(delimiters)} delimiter macros, {examined} definitions examined)"
    )
    # A parse that finds nothing would report zero unbraced and pass.
    if suspect_parse(delimiters, examined):
        print(
            f"  FAIL the guard found fewer than {MIN_DELIMITER_MACROS} delimiter "
            f"macros or {MIN_DEFINITIONS} definitions, so the parse is suspect"
        )
        return False
    if unsupported_commands(text):
        print("  FAIL macros.qmd uses a definition command the guard cannot read")
        return False
    for name in bad:
        print(f"  FAIL {name} needs a braced body, {{...}}, so an exponent rises")
    return guard_self_test() and not bad


def overridden_names(header, engine):
    """Names whose macros.qmd definition differs once the document starts."""
    macros = (ROOT / "macros.qmd").read_text()
    names = sorted(set(DEFINED.findall(macros)))
    copies = [
        r"\expandafter\let\csname before@%s\expandafter\endcsname\csname %s\endcsname" % (n, n)
        for n in names
    ]
    compares = [
        r"\expandafter\ifx\csname before@%s\expandafter\endcsname\csname %s\endcsname"
        r"\else\typeout{OVERRIDDEN %s}\fi" % (n, n, n)
        for n in names
    ]
    unicode_math = r"\usepackage{unicode-math}" if engine == "lualatex" else r"\usepackage[T1]{fontenc}"
    lines = [
        r"\documentclass{article}",
        r"\usepackage{xcolor,amsmath,amssymb}",
        unicode_math,
        header,
        macros,
        *copies,
        r"\usepackage{hyperref}",
        r"\begin{document}",
        *compares,
        "x",
        r"\end{document}",
    ]
    with tempfile.TemporaryDirectory() as tmp:
        (pathlib.Path(tmp) / "names.tex").write_text("\n".join(lines))
        res = subprocess.run(
            [engine, "-interaction=nonstopmode", "names.tex"],
            cwd=tmp, capture_output=True, text=True, errors="replace",
        )
    if res.returncode != 0 or "Transcript written" not in res.stdout:
        print(res.stdout[-2000:])
        raise RuntimeError(f"{engine} did not compile the name-override document")
    return set(re.findall(r"^OVERRIDDEN (\w+)", res.stdout, re.M))


def override_guard():
    """macros-pdf-header.tex must restore every name that hyperref or unicode-math redefines."""
    header = (ROOT / "macros-pdf-header.tex").read_text()
    split = re.search(r"\\labmacros@textnames\}\{([\w,]+)\}", header).group(1)
    by_mode = set(split.split(","))
    ok = True
    for engine in ("pdflatex", "lualatex"):
        control = overridden_names(r"\usepackage{bbm}", engine)
        if not by_mode <= control:
            print(f"override guard: FAIL, the {engine} control without the header saw only {sorted(control)}")
            ok = False
        # These seven change on purpose: they keep their text meaning outside math.
        # _tests/header-overrides.qmd checks what they print.
        left = overridden_names(header, engine) - by_mode
        for name in sorted(left):
            print(f"override guard: FAIL, {engine} replaces \\{name} after macros.qmd; add it to macros-pdf-header.tex")
        ok = ok and not left
        print(f"override guard: {engine} replaces {len(control)} names without the header, {len(left)} unrestored with it")
    return ok


def render_checks():
    ok = True
    env = os.environ.copy()
    engine = env.get("CHECK_LATEX_ENGINE")
    for stem, wanted in EXPECTED.items():
        src = ROOT / "_tests" / f"{stem}.qmd"
        cmd = ["quarto", "render", str(src), "--to", "pdf"]
        if engine:
            cmd += ["-M", f"pdf-engine:{engine}"]
        res = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
        pdfs = list((ROOT / "_site").rglob(f"{stem}.pdf")) + list(
            (ROOT / "_tests").glob(f"{stem}.pdf")
        )
        if res.returncode != 0 or not pdfs:
            print(f"render {stem}: FAIL (LaTeX error)")
            print(res.stdout[-2000:] + res.stderr[-2000:])
            ok = False
            continue
        text = subprocess.run(
            ["pdftotext", str(pdfs[0]), "-"], capture_output=True, text=True
        ).stdout
        # NFKD, not NFKC: a hat that lands on a letter with a precomposed
        # circumflex (Ê, say) must stay a separate HAT so it can be counted.
        def fold(t):
            return re.sub(r"\s+", "", unicodedata.normalize("NFKD", t))

        text = fold(text)
        # pdftotext places a hat after the next glyph on some engines (after a
        # comma that follows the letter, say), so compare without hats and
        # require the hats separately.
        stem_ok = True
        hats_wanted = sum(fold(s).count(HAT) for s in wanted)
        if text.count(HAT) < hats_wanted:
            print(
                f"render {stem}: FAIL, extracted text has {text.count(HAT)} hats,"
                f" expected at least {hats_wanted}"
            )
            stem_ok = False
        bare = text.replace(HAT, "")
        for s in wanted:
            if fold(s).replace(HAT, "") not in bare:
                print(f"render {stem}: FAIL, extracted text lacks {s!r}; got {text[:200]!r}")
                stem_ok = False
        if stem_ok:
            print(f"render {stem}: rendered")
        ok = ok and stem_ok
    return ok


if __name__ == "__main__":
    good = static_guard()
    good = brace_guard() and good
    good = override_guard() and good
    good = render_checks() and good
    sys.exit(0 if good else 1)
