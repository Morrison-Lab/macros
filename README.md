# macros

This repository holds the LaTeX macros for the math in the Morrison Lab's course notes.

**[The macros website](https://morrison-lab.github.io/macros/)** says how to load the macros in HTML, slides, PDF, EPUB, and Word.
It also has a searchable [macro reference](https://morrison-lab.github.io/macros/macros-table.html)
and the reasons for the lab's [notation choices](https://morrison-lab.github.io/macros/notation-choices.html).
Its home page is [`index.qmd`](index.qmd), so edit that file to change those instructions.

To add the macros to a repository as a Git submodule:

```bash
git submodule add https://github.com/Morrison-Lab/macros.git latex-macros
```

Use the path `latex-macros` in a new repository, as nearly all of ours do.
[`data/consumers.csv`](data/consumers.csv) lists them and their paths; add a row for yours.

To add or change a macro, read [`CONTRIBUTING.md`](CONTRIBUTING.md) first.

## License

The macro definitions and other code are under the [MIT License](LICENSE).
The documentation pages and prose are under
[Creative Commons Attribution 4.0 International](LICENSE-docs) (CC BY 4.0).
That covers `README.md`, `index.qmd`, `notation-choices.qmd`, `notation-across-sources.qmd`, `macros-table.qmd`, the demo pages and `docs/`.
`macros.qmd` and the files in `_extensions/` and `tools/` are code.
Quoted material and cited sources belong to their authors.
