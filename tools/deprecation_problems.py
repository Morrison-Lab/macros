"""Find deprecated macros that name no live macro to use instead (macros#417)."""
import re

BS = chr(92)
DEPRECATED = "deprecated, use"


def deprecation_problems(defs, interp):
    """What is wrong with the replacement that each deprecated macro names.

    An interpretation marks its macro with "deprecated, use" and the macro to
    use instead, the form that gha's check-literal-math-letters reads
    (macros#417). The first macro named there must be defined and must not be
    deprecated itself, or a reader is sent to a dead end.
    """
    replacement = {}
    for name, meaning in interp.items():
        _, marked, advice = meaning.partition(DEPRECATED)
        if marked:
            named = re.search(re.escape(BS) + r"([A-Za-z]+)", advice)
            replacement[name] = named.group(1) if named else None
    problems = []
    for name, new in replacement.items():
        if new is None:
            problems.append(f"{BS}{name} is deprecated and names no macro to use instead")
        elif new not in defs:
            problems.append(f"{BS}{name} says to use {BS}{new}, which is not defined")
        elif new in replacement:
            problems.append(f"{BS}{name} says to use {BS}{new}, which is deprecated too")
    return problems
