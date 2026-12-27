# Architecture Decision Records

This directory holds Architecture Decision Records (ADRs) for `macros`,
following the format popularized by
[Michael Nygard](https://cognitect.com/blog/2011/11/15/documenting-architecture-decisions.html).

Each record captures one significant decision: its context, the decision itself,
and the consequences.
Records are numbered sequentially and never deleted — a superseded decision is
marked as such and points at the record that replaces it.

## Records

- [0001 — Versioning strategy for `macros` as a git submodule](0001-macros-submodule-versioning.md)
- [0002 — Keep `macros.qmd` and `interpretations.tsv` as two hand-edited files](0002-one-table-for-macros.md)
