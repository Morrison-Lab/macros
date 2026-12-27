# 2. Keep `macros.qmd` and `interpretations.tsv` as two hand-edited files

Date: 2026-12-27

## Status

Accepted

## Context

Adding a macro takes a definition in `macros.qmd`, a row in `interpretations.tsv`,
a regenerated `data/symbols-all.csv`, and usually an entry in `notation-choices.qmd`.
CI checks that the first three agree.

[macros#420](https://github.com/Morrison-Lab/macros/issues/420) asks whether one table should replace the two hand-edited files.
Each macro would get one row, with its name, number of arguments, body, meaning, group, and status.
A script would then write `macros.qmd` and `data/symbols-all.csv`.
The repositories that load `macros.qmd` as a submodule would see no change.

A prototype answers the issue's four questions, on the 2,147 definitions of 2026-12-27.

### Can a script reproduce today's file byte for byte?

Yes.
Every definition has one of three forms:
`\def\name{body}`, `\providecommand{\name}[n]{body}`, or `\renewcommand{\name}[n]{body}`.
A table with the name, the command, the number of arguments, and the body gave back the same bytes.
One body spans two lines, so the table must quote it, or the body must first be joined into one line.

### Does the order of the definitions matter?

No, for the uses we can test.
With the definitions sorted by name, and again in random order,
all 26,700 distinct expressions on the pages of the 13 public consumers typeset in MathJax without an error,
and so did all 1,585 symbols of the macro reference.
`tools/check_latex.py` passed too.
TeX expands a macro's body only when the macro is used, which explains the result.
Three names are defined twice (`\resid`, `\stdresid`, and `\modresid`), each time with the same body.

### Do contributors lose anything by editing a table?

They lose an editor's LaTeX support, such as brace matching.
A body that contains a tab, a line break, or a double quote also needs the table's quoting rules.
They gain a pull request diff that shows a macro's body beside its meaning.

A table would not save much writing.
A rule can produce 644 of the 2,147 bodies (30%):

| Kind of body | Definitions |
| --- | --- |
| An alias for another macro | 305 |
| A symbol applied to its arguments, as in `\survf` | 261 |
| An estimator that uses `\est` or `\Est` | 49 |
| An estimator that uses `\hat` or `\widehat` | 29 |
| Anything else, which someone has to write | 1,503 |

### Do the checks get simpler?

They mostly move.
A missing or repeated meaning could no longer happen, so the checks for them would go.
`macros.qmd` must stay in the repository, because the consumers load it from there.
It would become a generated file, so it would need its own check that it matches the table.

The mistake that a table prevents is also rare.
From 2026-11-01 to 2026-12-27, 131 merges to `main` changed `macros.qmd`,
and 129 of them changed `interpretations.tsv` as well.

## Decision

Keep the two files.
Do not add a table that generates them.

A table is possible, but it would save one hand edit per macro and catch nothing that CI misses.
The move would also disrupt every open pull request that edits either file,
and every guide and tool that tells a reader to edit `macros.qmd`.

## Consequences

- A new macro still needs a definition and a row, and `tools/gen_symbols.py --check` catches a missing row,
  and from this change also a repeated row and a row for a macro that is not defined.
- The status of a macro stays in the text of its row ("deprecated, use"), and the macro reference shows it as a column.
- The definitions can be regrouped or sorted when that helps a reader, because their order does not matter.

### When to revisit

Reopen this decision if one of these becomes true:

- a tool needs a field for each macro that the text of a row cannot carry, such as a group that the macro reference sorts by;
- CI often fails because the two files disagree;
- most new definitions are aliases or estimators, which a rule could write.
