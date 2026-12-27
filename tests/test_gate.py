"""What a change is to blame for, and what not. Each test makes a commit, changes something and asks what got worse."""

from noworse.gate import Gate
from noworse.git import GitProblem
from noworse.project import in_folder
from noworse.settings import Settings
from tests.helpers import InRepository, long_function, nested, work

WIDE = "// " + "x" * 130 + "\n"
NO_COPIES = Settings(off=("copy",))  # Where the functions of a test look too much alike.


class Since(InRepository):
    def test_old_mess_never_counts(self):
        start = self.commit({"a.c": long_function("f", 70) + nested("g", 5) + WIDE})
        self.write({"a.c": "int added;\n" + long_function("f", 70) + nested("g", 5) + WIDE})
        self.assertEqual(self.worse_since(start), [])

    def test_worse_says_what_it_was_and_better_says_nothing(self):
        start = self.commit({"a.c": long_function("f", 70) + long_function("g", 70) + long_function("h", 50)})
        self.write({"a.c": long_function("f", 75) + long_function("g", 65) + long_function("h", 65)})
        expected = [("long_function", "a.c", "f", 75, 70), ("long_function", "a.c", "h", 65, None)]
        self.assertEqual(self.worse_since(start, NO_COPIES), expected)

    def test_committed_or_not_makes_no_difference(self):
        start = self.commit({"a.c": "int a;\n"})
        self.write({"a.c": nested("f", 4)})
        found = self.worse_since(start)
        self.assertEqual(found, [("deep_function", "a.c", "f", 4, None)])
        self.commit()
        self.assertEqual(self.worse_since(start), found)
        self.assertEqual(self.worse_since("HEAD"), [])

    def test_of_two_with_one_name_the_one_that_grew(self):
        start = self.commit({"a.c": long_function("f", 80) + long_function("f", 65)})
        self.write({"a.c": long_function("f", 80) + long_function("f", 70)})
        self.assertEqual(self.worse_since(start, NO_COPIES), [("long_function", "a.c", "f", 70, 65)])

    def test_a_line_that_was_edited_but_is_no_wider(self):
        start = self.commit({"a.c": WIDE + "int a;\n"})
        self.write({"a.c": "int a;\n" + WIDE.replace("x", "y")})
        self.assertEqual(self.worse_since(start), [])

    def test_of_two_wide_lines_the_new_one_is_named(self):
        start = self.commit({"a.c": WIDE})
        self.write({"a.c": "// " + "z" * 125 + "\n" + WIDE})
        [(finding, before)] = Gate(Settings()).since(self.git, start)
        self.assertEqual((finding.where, before), ("a.c:1", None))

    def test_a_file_that_moved_keeps_its_mess(self):
        start = self.commit({"old/a.c": long_function("f", 70), "old/b.c": long_function("g", 70)})
        self.run_git("mv", "old/a.c", "a.c")
        self.assertEqual(self.worse_since(start), [])
        self.commit({"a.c": long_function("f", 90)})
        self.run_git("mv", "a.c", "b.c")
        self.commit()
        self.assertEqual(self.worse_since(start), [("long_function", "b.c", "f", 90, 70)])

    def test_a_deleted_file_is_gone(self):
        start = self.commit({"a.c": long_function("f", 70)})
        (self.folder / "a.c").unlink()
        self.assertEqual(self.worse_since(start), [])

    def test_a_copy_of_something_the_change_did_not_touch(self):
        start = self.commit({"one/a.c": work("f", 9), "one/b.c": work("g", 9, "that").replace("-", "/")})
        self.write({"two/c.c": work("h", 9)})
        self.assertEqual([it[:3] for it in self.worse_since(start)], [("copy", "one/a.c", "two/c.c")])
        self.commit()
        self.assertEqual(self.worse_since("HEAD"), [])

    def test_modules(self):
        settings = Settings(modules={"engine": ("api.h",)})
        start = self.commit({"engine/api.h": "", "engine/inner.h": "", "a.c": '#include "engine/inner.h"\n'})
        self.write({"b.c": '#include "engine/inner.h"\n#include "engine/api.h"\n'})
        self.assertEqual(self.worse_since(start, settings), [("reach", "b.c", "engine/inner.h", "", 1, None)])

    def test_what_is_skipped_off_or_accepted(self):
        start = self.commit()
        self.write({"a.c": long_function("f", 70) + nested("g", 4), "vendor/b.c": nested("h", 9), "words.md": WIDE})
        deep, long = ("deep_function", "a.c", "g", 4, None), ("long_function", "a.c", "f", 70, None)
        self.assertEqual(self.worse_since(start), [deep, long])
        self.assertEqual(self.worse_since(start, Settings(off=("long_function",))), [deep])
        self.assertEqual(self.worse_since(start, Settings(skip=("*.c", "vendor/"))), [])
        self.assertEqual(self.worse_since(start, Settings(accepted={("deep_function", ("a.c", "g"))})), [long])
        self.assertEqual(self.worse_since(start, Settings(accepted={("long_function", ("a.c",))})), [deep])

    def test_line_ends_of_windows_change_nothing(self):
        start = self.commit({"a.c": "int a;\n" + "// " + "x" * 117 + "\n"})
        (self.folder / "a.c").write_bytes(b"int b;\r\n// " + b"x" * 117 + b"\r\n")
        self.assertEqual(self.worse_since(start), [])


class Start(InRepository):
    """Where the work began, if nobody says."""

    def start(self, branch=""):
        return self.git.ask("rev-parse", self.git.start_of_work(branch)).strip()

    def test_a_branch_began_where_it_left_main(self):
        left = self.commit({"a.c": "int a;\n"})
        self.run_git("switch", "-q", "-c", "work")
        self.commit({"b.c": "int b;\n"})
        self.assertEqual(self.start(), left)

    def test_on_main_it_is_what_was_pushed_last(self):
        pushed = self.commit()
        self.run_git("update-ref", "refs/remotes/origin/main", pushed)
        self.commit({"a.c": "int a;\n"})
        self.assertEqual(self.start(), pushed)

    def test_a_main_branch_with_another_name(self):
        left = self.commit()
        self.run_git("branch", "trunk")
        self.commit({"a.c": "int a;\n"})
        self.assertEqual(self.start("trunk"), left)
        with self.assertRaisesRegex(GitProblem, "no branch called nothing"):
            self.start("nothing")

    def test_before_the_first_commit_everything_is_new(self):
        self.write({"a.c": nested("f", 4)})
        expected = [("deep_function", "a.c", "f", 4, None)]
        self.assertEqual(self.worse_since(self.git.start_of_work("")), expected)
        self.run_git("add", "-A")
        self.assertEqual(self.worse_staged(), expected)


class Staged(InRepository):
    def test_only_what_is_staged(self):
        self.commit({"a.c": long_function("f", 70)})
        self.write({"a.c": long_function("f", 75), "b.c": nested("g", 4)})
        self.assertEqual(self.worse_staged(), [])
        self.run_git("add", "a.c")
        self.write({"a.c": long_function("f", 99)})
        self.assertEqual(self.worse_staged(), [("long_function", "a.c", "f", 75, 70)])

    def test_a_file_that_moved(self):
        self.commit({"a.c": long_function("f", 70)})
        self.run_git("mv", "a.c", "b.c")
        self.assertEqual(self.worse_staged(), [])

    def test_a_merge_is_the_work_of_others(self):
        self.commit({"a.c": "int a;\n"})
        self.run_git("switch", "-q", "-c", "other")
        self.commit({"b.c": nested("f", 4)})
        self.run_git("switch", "-q", "main")
        self.commit({"c.c": "int c;\n"})
        self.run_git("merge", "-q", "--no-commit", "other")
        self.assertEqual(self.worse_staged(), [])


class Scan(InRepository):
    def test_everything_in_a_folder(self):
        self.commit({"in/a.c": nested("f", 4) + work("g", 9), "out/b.c": nested("h", 4) + work("i", 9)})
        project = in_folder(self.folder, self.git.paths(), Settings())
        found = Gate(Settings()).scan(project, lambda path: path.startswith("in/"))
        expected = [("copy", ("in/a.c", "out/b.c")), ("deep_function", ("in/a.c",))]
        self.assertEqual(sorted((it.rule, it.files) for it in found), expected)
