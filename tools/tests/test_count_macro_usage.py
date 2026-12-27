"""Self-test for tools/count_macro_usage.py (macros#417)."""
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import count_macro_usage as c  # noqa: E402

BS = chr(92)
VX = BS + "vx"
FENCE = "`" * 3


def page(*lines):
    return "\n".join(lines)


def test_a_line_counts_once_and_longer_names_stay_apart():
    counts = c.count_page(page(f"${VX} + {VX}$", f"${VX}$", f"${VX}s$"))
    assert counts == {"vx": [2, 0], "vxs": [1, 0]}, counts


def test_code_is_counted_apart_with_doubled_backslashes():
    counts = c.count_page(page(
        f"{FENCE}{{r}}", f'cat("${BS}{VX}$")', FENCE, f"`{VX}` is ${VX}$"))
    assert counts == {"vx": [1, 2]}, counts


def test_a_raw_latex_block_is_text():
    counts = c.count_page(page(f"{FENCE}{{=latex}}", VX, FENCE))
    assert counts == {"vx": [1, 0]}, counts


def test_a_shorter_fence_does_not_close_a_longer_one():
    counts = c.count_page(page(FENCE + "`", FENCE, VX, FENCE + "`", VX))
    assert counts == {"vx": [1, 1]}, counts


def test_a_line_break_command_is_not_part_of_the_next_name():
    counts = c.count_page(f"a {BS}{BS}vx")
    assert "vx" not in counts, counts


def test_comments_are_skipped():
    counts = c.count_page(page(f"<!-- {VX}", f"{VX} -->", f"${VX}$"))
    assert counts == {"vx": [1, 0]}, counts


def git(folder, *args):
    subprocess.run(
        ["git", "-C", str(folder), "-c", "user.name=t", "-c", "user.email=t@t", *args],
        check=True, capture_output=True)


def test_a_clone_is_read_at_the_ref_and_skips_copies_and_links():
    with tempfile.TemporaryDirectory() as tmp:
        clone = Path(tmp)
        (clone / "a.qmd").write_text(f"${VX}$\n", encoding="utf-8")
        (clone / "b.md").write_text(f"é ${VX}$\n${VX}$\n", encoding="utf-8")
        (clone / "c.R").write_text(VX, encoding="utf-8")
        (clone / "macros.qmd").write_text(VX, encoding="utf-8")
        (clone / "link.qmd").symlink_to("a.qmd")
        git(clone, "init", "-q")
        git(clone, "add", "-A")
        git(clone, "commit", "-qm", "x")
        (clone / "a.qmd").write_text("changed after the commit", encoding="utf-8")
        assert c.count_clone(clone, "HEAD", {"vx"}) == {"vx": [3, 0, 2]}


def test_a_row_for_a_missing_macro_or_repository_is_a_problem():
    rows = c.rows_for("o/r", {"vx": [1, 0, 1]})
    assert c.problems(rows, {"vx"}, ["o/r"]) == []
    assert len(c.problems(rows, {"vy"}, ["o/s"])) == 2


def test_the_file_is_sorted():
    rows = c.read_csv(c.OUT)
    assert rows and c.OUT.read_text(encoding="utf-8") == c.render(rows)


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
    print("ok")
