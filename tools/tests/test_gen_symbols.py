"""Self-test for tools/gen_symbols.py (macros#334)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import gen_symbols as g  # noqa: E402
from deprecation_problems import DEPRECATED  # noqa: E402

BS = chr(92)


def make(lines):
    return g.parse_definitions("\n".join(lines))


def test_alias_chain_shares_one_row():
    defs = make(
        [
            BS + "def" + BS + "a{" + BS + "mu}",
            BS + "def" + BS + "b{" + BS + "a}",
            BS + "def" + BS + "c{" + BS + "b}",
        ]
    )
    rows = g.build_rows(defs, {"a": "x"})
    assert len(rows) == 1, rows
    assert rows[0]["macros"] == " ".join(BS + n for n in "abc")


def test_same_body_shares_row_but_arg_count_separates():
    defs = make(
        [
            BS + "def" + BS + "p{" + BS + "alpha}",
            BS + "def" + BS + "q{" + BS + "alpha}",
            BS + "providecommand{" + BS + "r}[1]{" + BS + "alpha_{#1}}",
        ]
    )
    rows = g.build_rows(defs, {})
    assert len(rows) == 2, rows


def test_alias_of_a_macro_with_arguments_shows_them():
    defs = make(
        [
            BS + "providecommand{" + BS + "E}[1]{" + BS + "mathbb{E}[#1]}",
            BS + "def" + BS + "Ef{" + BS + "E}",
        ]
    )
    rows = g.build_rows(defs, {})
    symbols = {r["macros"]: r["symbol"] for r in rows}
    assert symbols[BS + "Ef"] == BS + "Ef{a}", symbols


def test_different_symbols_do_not_merge():
    defs = make([BS + "def" + BS + "p{x}", BS + "def" + BS + "q{y}"])
    assert len(g.build_rows(defs, {})) == 2


def test_non_letter_names_and_multiline_bodies_are_parsed():
    text = "\n".join(
        [
            BS + "def" + BS + "~{" + BS + "approx}",
            BS + "def" + BS + "'{^{" + BS + "top}}",
            BS + "providecommand{" + BS + "1}[1]{" + BS + "text{1}_{#1}}",
            BS + "def" + BS + "multi{" + BS + "a =",
            BS + "deriv{x}" + BS + "deriv{y}}",
        ]
    )
    defs = g.parse_definitions(text)
    assert set(defs) == {"~", "'", "1", "multi"}, defs
    assert defs["1"][0] == 1
    assert "deriv{y}" in defs["multi"][1]


def test_grouped_names_keep_every_meaning():
    # macros#485: two macros that print D with different meanings.
    defs = make([BS + "def" + BS + "fm{D}", BS + "def" + BS + "div{D}"])
    rows = g.build_rows(defs, {"fm": "a feature map", "div": "a divergence"})
    assert len(rows) == 1, rows
    assert rows[0]["interpretation"] == "a feature map; or a divergence", rows


def test_alias_meaning_gives_way_to_its_target():
    defs = make(
        [BS + "def" + BS + "x{" + BS + "alpha}", BS + "def" + BS + "y{" + BS + "x}"]
    )
    interp = {
        "x": "Greek letter alpha",
        "y": "Greek letter alpha (alias for " + BS + "x)",
    }
    rows = g.build_rows(defs, interp)
    assert rows[0]["interpretation"] == "Greek letter alpha", rows


def test_an_alias_meaning_alone_is_kept():
    defs = make(
        [BS + "def" + BS + "x{" + BS + "alpha}", BS + "def" + BS + "y{" + BS + "x}"]
    )
    rows = g.build_rows(defs, {"y": "alpha (alias)"})
    assert rows[0]["interpretation"] == "alpha (alias)", rows


def test_meanings_that_differ_only_in_parentheses_are_one():
    defs = make([BS + "def" + BS + "p{q}", BS + "def" + BS + "r{q}"])
    rows = g.build_rows(defs, {"p": "real numbers (R)", "r": "real numbers"})
    assert rows[0]["interpretation"] == "real numbers (R)", rows


def test_deprecated_macro_must_name_a_live_replacement():
    defs = make([BS + "def" + BS + n + "{" + n + "}" for n in "abcde"])
    interp = {
        "a": "current",
        "b": "old a; deprecated, use " + BS + "a",
        "c": "older a; deprecated, use " + BS + "b",
        "d": "oldest a; deprecated, use " + BS + "gone",
        "e": "lost; deprecated, use the word",
    }
    problems = g.deprecation_problems(defs, interp)
    assert len(problems) == 3, problems
    assert problems[0].endswith("deprecated too"), problems
    assert problems[1].endswith("not defined"), problems
    assert "names no macro" in problems[2], problems


def test_each_interpretation_row_must_match_one_macro():
    defs = make([BS + "def" + BS + "a{x}", BS + "def" + BS + "b{y}"])
    rows = ["name\tinterpretation", BS + "a\tfirst", BS + "b\tsecond"]
    assert g.interpretation_problems(defs, "\n".join(rows) + "\n") == []
    rows += [BS + "a\tagain", BS + "gone\tthird"]
    problems = g.interpretation_problems(defs, "\n".join(rows) + "\n")
    assert problems == [BS + "a has 2 rows", BS + "gone has a row but no definition"]


def test_every_interpretation_row_matches_one_macro():
    defs = g.parse_definitions(g.MACROS.read_text(encoding="utf-8"))
    assert g.interpretation_problems(defs, g.INTERP.read_text(encoding="utf-8")) == []


def test_every_deprecated_macro_names_a_live_replacement():
    defs = g.parse_definitions(g.MACROS.read_text(encoding="utf-8"))
    interp = g.read_interpretations(g.INTERP)
    assert any(DEPRECATED in meaning for meaning in interp.values())
    assert g.deprecation_problems(defs, interp) == []


def test_every_definition_line_in_macros_qmd_is_parsed():
    text = g.MACROS.read_text(encoding="utf-8")
    defs = g.parse_definitions(text)
    assert g.count_definition_lines(text) - len(defs) == g.REDEFINITIONS


def test_generated_file_is_current():
    defs = g.parse_definitions(g.MACROS.read_text(encoding="utf-8"))
    interp = g.read_interpretations(g.INTERP)
    text = g.render(g.build_rows(defs, interp))
    assert g.OUT.read_text(encoding="utf-8") == text


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
    print("ok")
