"""Find rows of interpretations.tsv that do not match one macro each (macros#420)."""
from collections import Counter

BS = chr(92)


def interpretation_problems(defs, text):
    """The names that interpretations.tsv repeats, and those macros.qmd does not define.

    The macro reference joins the two files by name, so a repeated name shows
    its macro twice, and a name with no definition is never shown.
    """
    names = [line.partition("\t")[0].removeprefix(BS) for line in text.splitlines()[1:]]
    problems = [f"{BS}{name} has {n} rows" for name, n in Counter(names).items() if n > 1]
    problems += [f"{BS}{name} has a row but no definition"
                 for name in dict.fromkeys(names) if name not in defs]
    return problems
