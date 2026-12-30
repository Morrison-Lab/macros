# Numbered citations

Shared citation settings for the lab's Quarto notes sites.

- A bracketed citation, `[@key]`, prints as a number: `[1]`, or `[1, p. 5]` with a locator.
- An in-text citation, `@key`, prints the author name and the number: `James and Witten [1]`, `Hastie et al. [2]`.
- Any locator prints inside the brackets: `[@key, Section 9.3, p. 449]` prints as `[1, Sec. 9.3, p. 449]`, and `[@key, Theorem 2]` as `[1, Theorem 2]`.

## Use

A site that carries this repository as the `latex-macros` submodule adds to its `_quarto.yml`:

```yaml
csl: latex-macros/citations/numeric-author.csl
filters:
  - latex-macros/citations/numeric-citations.lua
```

Keep any filters the site already lists, in their existing order.

## Files

- `numeric-author.csl` is the IEEE style (CC BY-SA 3.0, by Michael Berkowitz and contributors) with the author name added before the number in each in-text citation.
- `numeric-citations.lua` is a Pandoc filter that runs before citeproc.
  It marks every citation that is not an in-text `@key` as author-suppressed, so citeproc prints only the number.
  It also puts each locator in braces.
  Without them, citeproc prints everything after the first label and its numbers outside the brackets, as in `[1, Sec. 9.3], p. 449`.
  A locator that holds a link, a formula, emphasis, or code stays as written, because citeproc cannot print those in a locator.
  The filter also chooses between a label's singular and plural form, because citeproc prints `Secs. 9.3, p. 449` for one section.

The filter must run before citeproc.
Quarto does this for a `filters:` entry.
With the plain Pandoc command line, put `--lua-filter` before `--citeproc`.

`tools/test_numeric_citations.py` checks what each form of citation prints.
