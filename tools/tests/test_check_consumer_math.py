"""Self-test for tools/check_consumer_math.py (macros#418).

The last test runs MathJax, so mathjax-full must be resolvable.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import check_consumer_math as c  # noqa: E402
import gen_symbols  # noqa: E402

BS = chr(92)


def test_math_is_found_in_text_and_not_in_code_or_comments():
    page = "\n".join([
        "The mean $" + BS + "mu$ and $x$, but `$code$` is not math.",
        "<!-- $comment$ -->",
        "$$",
        "a",
        "= b",
        "$${#eq-ab}",
        "```{r}",
        "df$one + df$two",
        "```",
    ])
    assert c.math_of(page) == {
        (BS + "mu", False), ("x", False), ("a\n= b", True)}, c.math_of(page)


def test_prices_and_escaped_dollars_are_not_math():
    assert c.math_of("It costs $5 or $10, and " + BS + "$x" + BS + "$ is text.") == set()
    assert c.math_of("one $ here\n\nand another$ there") == set()


def test_private_repositories_are_left_out():
    names = c.public_consumers()
    assert "Morrison-Lab/mds" in names, names
    assert "Morrison-Lab/lds" not in names, names


def test_only_new_and_unlisted_breaks_count():
    expressions = [(BS + "a", False), (BS + "b{x}", True), (BS + "ab", False)]
    before, after = {"0": "old"}, {"0": "old", "1": "new", "2": "new"}
    assert c.newly_broken(before, after, expressions, "") == ["1", "2"]
    body = "macro-change-ok: " + BS + "b the sites change next"
    assert c.newly_broken(before, after, expressions, body) == ["2"]


def test_mathjax_reports_a_removed_macro_and_a_changed_argument_count():
    def defs(*lines):
        return gen_symbols.parse_definitions("\n".join(lines))

    new_command = BS + "providecommand{" + BS
    old = defs(new_command + "one}[1]{(#1)}", new_command + "gone}{g}")
    new = defs(new_command + "one}[2]{(#1, #2)}")
    expressions = [("x", False), (BS + "one{x}", True), (BS + "gone", False),
                   (BS + "ownmacro", False)]
    before, after = c.failures(old, new, expressions)
    assert set(before) == {"3"}, before
    assert set(after) == {"1", "2", "3"}, after


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
    print("ok")
