"""Self-test for tools/notation_gaps.py (macros#416)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import notation_gaps as g  # noqa: E402

BS = chr(92)
# old is another name for new; used and rare have no reasons on the page.
DEFS = {
    "new": (0, "n"), "old": (0, BS + "new"), "used": (0, "u"), "rare": (0, "r"),
}
PAGE = f"""Text before the first heading names `{BS}used`.

## First {{#sec-first}}

We write `{BS}old`.

##### No id here

## Second {{#sec-second .unnumbered}}

Only math: ${BS}used$, and `{BS}unknown`.

## References {{#references .unnumbered}}
"""


def test_a_section_runs_to_the_next_heading_with_an_id():
    found = g.sections(PAGE)
    assert [anchor for _, anchor, _ in found] == [
        "sec-first", "sec-second", "references"], found
    assert "No id here" in found[0][2], found


def test_only_a_macro_of_ours_in_code_is_named():
    bodies = {anchor: body for _, anchor, body in g.sections(PAGE)}
    assert g.named_macros(bodies["sec-first"], DEFS) == {"old"}
    assert g.named_macros(bodies["sec-second"], DEFS) == set()


def test_another_name_for_a_symbol_covers_it():
    assert g.uncovered(DEFS, {"old"}) == {"used", "rare"}


def test_the_report_lists_the_silent_section_and_the_much_used_macro():
    rows = [
        {"macro": BS + "used", "lines": "60"},
        {"macro": BS + "used", "lines": "50"},
        {"macro": BS + "rare", "lines": "99"},
        {"macro": BS + "new", "lines": "500"},
    ]
    text = g.report(PAGE, DEFS, rows, 100)
    assert "name no macro (1)" in text, text
    assert "- Second (`#sec-second`)" in text, text
    assert "no section names (1)" in text, text
    assert f"- `{BS}used`: 110 lines" in text, text


if __name__ == "__main__":
    for name, test in sorted(globals().items()):
        if name.startswith("test_"):
            test()
            print(f"ok {name}")
