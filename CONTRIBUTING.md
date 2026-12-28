# Contributing

## `macros.qmd` must contain only macro definitions — no comments

`macros.qmd` is consumed raw across four different paths, and no comment
syntax works in all of them:

| Path | How `macros.qmd` is used | `%` comment | `<!-- -->` comment |
|---|---|---|---|
| `macros-table.qmd` (MathJax embed + searchable table) | parsed line-by-line in R | **breaks** (only `<!--` is stripped; a `%` line is appended to and corrupts the preceding definition) | stripped, OK |
| `macros-header.html` loader (HTML / RevealJS) | parsed line-by-line in JS | skipped, OK | skipped, OK |
| `include-in-header: macros.qmd` (PDF) | inserted raw into the **LaTeX preamble** | OK (LaTeX comment) | **breaks** (`Missing \begin{document}`) |
| `{{< include macros.qmd >}}` shortcode (PDF) | included as **markdown body**, run through pandoc | **breaks** (`Missing $`; pandoc emits the prose + stray `\commands`) | OK (pandoc drops it) |

Because no comment style is safe in every column (`%` breaks the R parser and
the shortcode PDF; `<!-- -->` breaks the include-in-header PDF), **the only
safe choice is no comments at all**. Keep `macros.qmd` as a flat list of
`\def` / `\providecommand` definitions. Put any explanatory notes here instead.

## Adding a new estimand macro group

When you add a new estimand macro group (probability, risk, odds, rate,
hazard, ratio/factor types, …) near the top of `macros.qmd`, add the matching
estimator (hat-wrapped) versions in the estimator section at the bottom,
following these rules:

1. **Zero-arg:** `\def\hfoo{\hat{\foo}}`
2. **One-arg function:** `\providecommand{\hfoof}[1]{\hfoo\paren{#1}}`
3. **One `\def` alias per estimand alias, pointing at the canonical estimator:**
   `\def\hfooalias{\hfoo}` (zero-arg) and `\def\hfoofalias{\hfoof}` (function
   form). For example, `\risk`/`\prev` are estimand aliases of `\prob`, so
   `\hrisk`/`\hprev` are defined as `\def\hrisk{\hprob}` / `\def\hprev{\hprob}`.
4. **Add an entry for every new macro to `interpretations.tsv`** — the
   `macros-table.qmd` build fails if any macro is missing an interpretation.

See [issue #58](https://github.com/Morrison-Lab/macros/issues/58) for background
and motivation on the estimator macros.

## `\h...` vs `\e...` estimator macros

`\hfoo`-style macros (e.g. `\hb`, `\hsurv`, `\hhazratio`) are the legacy
estimator family: they apply the hat accent directly (`\hat{...}` /
`\widehat{...}`), frozen for backward compatibility. Do not rename or
remove them.

`\efoo`-style macros are the parallel, forward-looking family: same
estimators, but composed through the indirection macros `\est{#1}`
(`\hat{#1}`) and `\Est{#1}` (`\widehat{#1}`) instead of applying the accent
directly. If the estimator symbol ever changes, only `\est`/`\Est` need to
change — every `\efoo` macro picks it up automatically, while the `\hfoo`
family stays pinned to `\hat`/`\widehat` forever.

When adding a new estimator macro group, define both:

1. **Legacy (`\h...`):** as above — `\hat{...}` / `\widehat{...}` directly.
2. **Forward-looking (`\e...`):** the same macro name with the leading `h`
   replaced by `e`, composed through `\est`/`\Est` instead of `\hat`/`\widehat`.
   Use `\est` for macros that used `\hat` (single symbols/short expressions)
   and `\Est` for macros that used `\widehat` (operatorname-wrapped
   multi-letter symbols, e.g. `Var`, `Cov`, `SD`, `SE`) — mirror whichever
   width the original `\h...` macro chose. Alias chains mirror too: if
   `\def\hfooalias{\hfoo}`, then `\def\efooalias{\efoo}`.
3. **Add an `interpretations.tsv` entry for every new `\e...` macro too**
   (same rule as above).

See issue #75's follow-up discussion for background on this split.

## Deprecating a macro

Never remove a macro that a page still uses.
End its row in `interpretations.tsv` with "deprecated, use" and the macro to use instead,
as in `deprecated, use \truemean`.
The macro reference then shows it as deprecated,
`tools/gen_symbols.py --check` confirms that the replacement is defined and not deprecated itself,
and gha's `check-literal-math-letters` reports a new use in each repository that runs it with this submodule at `latex-macros/`.

## Brace a definition that ends in a delimiter macro

A script after a delimiter macro attaches to the empty `\mathclose{}` atom.
The delimiter macros are the ones whose body ends in `\mathclose{}`,
such as `\paren`, `\sb`, `\cb`, `\angb`, `\abs`, `\norm`, `\floor`, `\ceiling` and `\cbmat`.
An exponent then does not rise over a tall argument
([macros#147](https://github.com/Morrison-Lab/macros/pull/147)).
Wrap the whole body in one extra pair of braces:
`\providecommand{\Pf}[1]{{\P \paren{#1}}}`.
`python3 tools/check_latex.py` fails on a definition
(`\providecommand`, `\renewcommand`, `\newcommand`, `\def`, `\gdef` or `\DeclareRobustCommand`)
whose body ends in a delimiter group and is not wrapped.
It also fails, because it cannot read them, on `\NewDocumentCommand` and the other xparse definition commands,
and on a definition whose body brace is never closed.
It also fails when a script (`^`, `_` or `'`) follows a delimiter group at any depth of a body,
and when a zero-argument alias such as `\def\set{\cb}` names a delimiter macro,
because the alias passes its argument on and so cannot be braced.
Give the alias an argument instead: `\providecommand{\set}[1]{{\cb{#1}}}`.

## Update `notation-choices.qmd` with every macro change

Whenever you add, rename, remove or change the output of a macro in `macros.qmd`,
update [`notation-choices.qmd`](notation-choices.qmd) in the same pull request.
Each entry there states our convention, the reasons for it, and the other conventions readers will meet in other sources.
If the page is already accurate after your change, add the `no-notation-change` label.
Then explain in the pull request description why the page needs no change.
[`check-notation-choices.yml`](.github/workflows/check-notation-choices.yml) fails a pull request
that changes `macros.qmd` without changing `notation-choices.qmd`, unless it has the label.
It cannot tell whether the entry is right, so read the entry against the macro yourself.

Name each macro in inline code, as in `` `\modelfam` ``, in the section that explains it:
the macro reference finds the macro there and links its row to that section.
The end of the reference lists the sections that name no macro.

## Check who uses a macro before you change it

[`data/macro-usage.csv`](data/macro-usage.csv) says how many lines and files of each notes repository use each macro.
[`data/consumers.csv`](data/consumers.csv) lists the repositories that load `macros.qmd` as a submodule and whether they are counted.
Repositories of grading materials are listed but not counted,
so search those yourself before you remove a macro.
A repository missing from the list needs a row there first.

Its `pin_updates` column says how each repository gets a new macro:

- `dependabot`: Dependabot opens a weekly pull request that updates the submodule;
- `by hand`: the repository's Dependabot settings say that people update it on purpose;
- `none`: nothing updates it, and no file says why.

[`check-macro-changes.yml`](.github/workflows/check-macro-changes.yml) fails a pull request
that removes a macro in use, or changes how many arguments it takes.
Change the uses in the repositories it names first.
Then add one line per macro to the pull request description, with a link to that work:

```text
macro-change-ok: \oldname https://github.com/Morrison-Lab/lds/pull/123
```

[`check-consumer-math.yml`](.github/workflows/check-consumer-math.yml) goes further for the public repositories:
it typesets the math on their pages with the old and the new macros,
and fails on an expression that only the new macros break, such as one that needs a macro you deleted.
The same `macro-change-ok:` line allows it.

Neither check can see that a macro prints a different symbol,
so say in the description what a macro prints before and after.

`python3 tools/count_macro_usage.py --check` fails when `macros.qmd` no longer defines a macro that a counted repository uses.
Refresh the counts from a folder that holds clones of those repositories, after a `git fetch` in each:

```bash
python3 tools/count_macro_usage.py --clones <folder>
```

A repository with no clone there keeps its earlier counts.
To find raw uses of a symbol that a macro should print, add `--command`, as in `--command Phi`:
the script then prints the counts and writes no file.

To find notation whose reasons are not recorded yet, run:

```bash
python3 tools/notation_gaps.py
```

It lists the much-used macros that no section of [`notation-choices.qmd`](notation-choices.qmd) names,
and the sections that name no macro, so no row of the macro reference links to them.
The summary page of each [`check-symbols.yml`](.github/workflows/check-symbols.yml) run shows the same list.
It is a report and fails nothing, because many macros need no reasons.

## Before pushing

Render the site and both demos to make sure nothing broke across the four
consumption paths above:

```bash
quarto render                                  # whole site (HTML)
quarto render demo-include-in-header.qmd --to pdf
quarto render demo-shortcode.qmd --to pdf
```
