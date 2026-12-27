"""Self-test for tools/check_macro_changes.py (macros#418)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import check_macro_changes as c  # noqa: E402

BS = chr(92)
CENSUS = "macro,repository,lines,code_lines,files\n" + "".join(
    f"{BS}{name},o/{repo},{lines},1,1\n"
    for name, repo, lines in [("a", "r", 3), ("a", "s", 2), ("b", "r", 0)]
)


def test_a_removed_macro_and_a_new_argument_count_are_changes():
    old = {"a": (0, "x"), "b": (1, "#1"), "c": (0, "y")}
    new = {"b": (2, "#1#2"), "c": (0, "z")}
    assert c.changed_macros(old, new) == {
        "a": "is removed", "b": "takes 2 arguments instead of 1"}


def test_an_alias_has_the_arguments_of_its_target():
    old = {"a": (1, "#1"), "b": (0, BS + "a")}
    new = {"a": (1, "#1"), "b": (1, BS + "a{#1}")}
    assert c.changed_macros(old, new) == {}


def test_only_text_uses_count():
    assert c.uses(CENSUS) == {"a": ["o/r (3 lines)", "o/s (2 lines)"]}


def test_a_change_to_a_used_macro_fails_until_the_body_allows_it():
    changes, used = {"a": "is removed", "z": "is removed"}, c.uses(CENSUS)
    assert len(c.problems(changes, used, "")) == 1
    assert len(c.problems(changes, used, f"macro-change-ok: {BS}ab done")) == 1
    assert len(c.problems(changes, used, f"macro-change-ok: {BS}a")) == 1
    assert c.problems(changes, used, f"x\nmacro-change-ok: `{BS}a` link") == []


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
    print("ok")
