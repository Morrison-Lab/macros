# CLAUDE.md

Guidance for AI agent sessions working in this repository.
Style and rendering rules live in
[`.github/copilot-instructions.md`](.github/copilot-instructions.md)
and [`CONTRIBUTING.md`](CONTRIBUTING.md);
read both before editing `macros.qmd`.

## Standing merge policy (`mwc`)

- **Standing `mwc` is active by default in `Morrison-Lab/macros`**:
  AI agent sessions may squash-merge a pull request here
  once it is fully clean,
  without asking first,
  unless told otherwise for a specific PR or session.
  (Directive from the maintainer, d-morrison, 2026-10-02.)

- **"Fully clean" is the lab's definition**, in
  [ai-config's `shared/workflow/fully-clean.md`](https://github.com/Morrison-Lab/ai-config/blob/main/shared/workflow/fully-clean.md):
  CI green on the current head,
  a clean review verdict on that same head,
  no reviewer disagreeing and no review still running,
  and every finding addressed, rebutted or deferred.
  Where it can run,
  ai-config's `scripts/check-pr-fully-clean.py` is the check.
  See exit 0 on the current head before every standing-`mwc` merge.
  A cloud session can run it as `python3 <plugin root>/scripts/check-pr-fully-clean.py <N> -R Morrison-Lab/macros`.
  The checker builds a REST payload there in place of GraphQL (checked on macros#445, 2026-11-28).
  Run it alone in its Bash call, with no pipe after it, or the merge hook does not credit its line.
  A passing check with annotations still fails it.
  Read the annotations with `scripts/batch-read-annotations.py --repo Morrison-Lab/macros --sha <head>`,
  post a PR comment that begins `Annotation dispositions for head <sha7>:`,
  and rerun with `--annotations-read <ids>`.
  Remote Control on the XPS is the fallback.
  A hand reading of the check runs and the review verdict does not replace it
  ([macros#298](https://github.com/Morrison-Lab/macros/pull/298) was merged that way on 2026-10-25 and checked only afterwards).

- **Why:** this repository is shared notation for several lab sites,
  so a new macro often blocks work downstream until it merges.

- **The grant removes the asking, not the bar.**
  A PR that is not fully clean still waits,
  and a reviewer's skip notice is not a clean verdict.

- **Do:** merge a fully clean macros PR,
  and say in the same reply that you merged it and why it qualified.

- **Don't:** read this as covering a PR in another repository,
  such as the downstream bump of a `latex-macros` submodule.

## Working on macros

- **Review nits are required here, not optional.**
  Style drift in a shared macro spreads to every notes repository.
  Use `\paren{}` rather than raw parentheses inside a macro,
  and build on existing macros (`\vecf`, `\MSEt`, `\RMSEt`) instead of re-expanding them.
  Re-run the review (a comment that begins with `/review`) after fixing, before asking for `mwc`.

- **Check for an existing key before adding a row to `interpretations.tsv`.**
  `macros-table.qmd` joins macros to that file by name, so a duplicate key renders two rows.
  Grep for the key first, including its leading backslash,
  and afterwards run `cut -f1 interpretations.tsv | sort | uniq -d` to confirm there are no duplicates.
  Write `(prints ...)` for the rendered expression or its name in words (`prints a plus sign`, `prints \vecf{\delta}`, `prints n_{T\posclass}`), without outer atom-grouping braces (`{+}`).

- **Regenerate `data/symbols-all.csv` after changing `macros.qmd` or `interpretations.tsv`.**
  Run `python3 tools/gen_symbols.py`, which writes one row per distinct symbol, and commit the result.
  `check-symbols.yml` runs `python3 tools/gen_symbols.py --check` and fails on a stale file,
  on a row with no interpretation, and on a definition line the parser skipped.
  It also typesets every symbol with `mathjax-full` (`tools/check_symbols_mathjax.py`) and fails if MathJax rejects one.
  Add a macro's `interpretations.tsv` row first, or the check names the macro with none.

- **A refactor that "leaves output unchanged" needs a measurement in MathJax and in LaTeX.**
  A macro that ends in `\mathclose{}` (such as `\paren`, `\sb`, `\cb`, `\norm` and `\angb`) must not have `^` or `_` placed right after it inside another macro:
  the script then attaches to the empty close atom and no longer rises over a tall argument.
  Wrap the delimited group instead, as in `{\paren{#1}}^{-1}` ([macros#147](https://github.com/Morrison-Lab/macros/pull/147)).
  Compare old and new with a tall argument (`\frac{a}{b}`) in `mathjax-full` and in pdflatex (compare `\ht`, `\dp` and `\wd` of a box),
  and include the rejected form as a control to prove the test can fail.

- **Check math without a browser** (Directive from the maintainer, Ezra, 2026-11-08: no browser use, headless Chromium and Playwright included).
  Typeset a test string with `mathjax-full` in node, and measure a LaTeX box with pdflatex.
  Read each `\providecommand{\name}[n]{body}` line of `macros.qmd` into the `TeX` input jax's `macros` option,
  because MathJax does not run `\providecommand` in math mode.
  An undefined macro prints as literal text instead of throwing,
  so compare the widths of the output, and keep an undefined macro as a control that must come out wide.
  `quarto render <page> --to html` is fine; do not open the result in a browser.
  If a check seems to need a browser, skip it and say so in the pull request.

- **Test a new macro with a subscript and an exponent in a compiled PDF.**
  `python3 tools/check_latex.py` does not exercise new macros,
  so also render a test `.qmd` that includes `macros.qmd` through `include-in-header`
  and covers `\condE{...}{...}^2`.
  Brace a macro body that ends in a delimiter macro (`{\E{...}}`).
  Do not defer the PDF check to CI.

- **After changing how a macro prints, scan for the old description in glyphs and in words.**
  Search `interpretations.tsv` for the glyph (decompose with NFD first, so precomposed letters match) and for words such as "tilde", "over", "above" and "hat",
  and grep `README.md`, `index.qmd`, `notation-choices.qmd`, `CONTRIBUTING.md` and `docs/`.
  Prefer rows that name the macro (`prints \vecf{\delta}`) over rows that hard-code a glyph.

- **Name new macros for their role, never for a letter.**
  Write `\eoutvar` for the estimated outcome (ŷ), not `\hy`,
  and `\bestmod` for the best model in the family, not `\starf`.
  Add a macro for any conceptually coherent chunk of an expression that appears twice,
  such as `\prederr` for fitted minus outcome.

- **Every change to a macro updates [`notation-choices.qmd`](notation-choices.qmd) in the same PR.**
  Adding, renaming, removing or changing what a macro prints needs an entry or an edit there:
  our convention, the reason for it, and the other conventions readers will meet in other sources.
  If the page is already accurate after your change, add the `no-notation-change` label.
  Then explain in the PR description why the page needs no change.
  CI will fail a PR that changes `macros.qmd` without changing `notation-choices.qmd`
  once two things have happened:
  `Morrison-Lab/gha` has published its `check-paired-file-change` check in the `v3` tag,
  and a caller workflow for it is added here ([#248](https://github.com/Morrison-Lab/macros/issues/248)).
  Until then nothing catches the omission, so check it yourself.
  (Directive from the maintainer, Ezra, 2026-10-19.)

- **Notes repositories never define a macro locally, even as a stopgap.**
  Order the work as: macros PR merges, the notes repository bumps its `latex-macros` pin, then the notes use the macro.

<!-- ai-config:begin (managed by Morrison-Lab/ai-config scripts/wire-repo-config.py) -->
## Cross-project agent rules (ai-config)

This repository follows the maintainer's cross-project agent rules in
[Morrison-Lab/ai-config](https://github.com/Morrison-Lab/ai-config).
If your harness has not already loaded them (Claude Code loads them through
the ai-config plugin), read
[AGENTS.md](https://github.com/Morrison-Lab/ai-config/blob/main/AGENTS.md)
before starting work, and follow it alongside this file.
This file's own instructions add to those rules, and win only where they are
more specific.
<!-- ai-config:end -->
