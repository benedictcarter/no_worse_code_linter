"""The command as somebody types it, and the settings file."""

import os
import subprocess
import sys
import unittest
from pathlib import Path

from noworse import settings
from tests.helpers import InRepository, nested

HERE = Path(__file__).parent.parent
GOOD = """
main_branch = "trunk"
off = ["copy"]
[limits]
depth = 5
[files]
skip = ["made/**"]
read_as = { ".shader" = "cpp" }
[[module]]
folder = "engine/"
offers = ["api.h"]
[[accept]]
rule = "deep_function"
at = ["a.c", "f"]
why = "it is a table"
"""
BAD = {
    "limit = 1": "the file cannot have 'limit'",
    "[limits]\nlines = 3": "cannot have 'lines'",
    "[limits]\ndepth = 0": "1 or more",
    "[limits]\ndepth = true": "whole number",
    'off = ["deep"]': "off cannot have 'deep'",
    '[[accept]]\nrule = "copy"\nat = "a.c"': "needs its why",
    '[[accept]]\nrule = "copy"\nwhy = "so"': "needs the rule",
    '[[module]]\noffers = ["a"]': "needs its folder",
    "off = [": "noworse.toml",
}


class Command(InRepository):
    def noworse(self, *words, folder="."):
        done = subprocess.run([sys.executable, "-m", "noworse", *words], cwd=self.folder / folder, capture_output=True,
                              text=True, encoding="utf-8", env={**os.environ, "PYTHONPATH": str(HERE)})
        return done.returncode, done.stdout, done.stderr

    def test_exit_codes(self):
        self.commit({"a.c": "int a;\n"})
        self.assertEqual(self.noworse(), (0, "nothing found\n", ""))
        self.write({"a.c": nested("f", 4)})
        code, says, _ = self.noworse()
        self.assertEqual(code, 1)
        self.assertRegex(says, r"^deep_function: .*\n  a\.c:1  f: 4 levels deep, .*  \(new\)\n$")
        self.assertEqual(self.noworse("--scan")[0], 0)
        code, _, problem = self.noworse("--since", "nonsense")
        self.assertEqual(code, 2)
        self.assertIn("nonsense", problem)

    def test_from_inside_a_folder(self):
        self.commit({"in/a.c": nested("f", 4), "b.c": nested("g", 5)})
        self.assertIn("in/a.c:1", self.noworse("--scan", folder="in")[1])
        self.assertNotIn("b.c", self.noworse("--scan", folder="in")[1])
        self.assertIn("b.c:1", self.noworse("--scan", "../b.c", folder="in")[1])

    def test_settings_are_read_and_mistakes_are_told(self):
        self.commit({"a.c": nested("f", 4), "noworse.toml": "[limits]\ndepth = 4\n"})
        self.assertEqual(self.noworse("--scan")[1], "nothing found\n")
        self.write({"noworse.toml": "[limits]\ndeep = 4\n"})
        self.assertEqual(self.noworse("--scan")[0], 2)

    def test_only_the_worst_unless_asked(self):
        self.commit({"a.c": "".join(nested(f"f{i}", 4) for i in range(13))})
        self.assertIn("and 3 more", self.noworse("--scan")[1])
        self.assertNotIn("more", self.noworse("--scan", "--all")[1])


class SettingsFile(InRepository):
    def load(self, text):
        self.write({settings.FILE: text})
        return settings.load(self.folder)

    def test_good(self):
        found = self.load(GOOD)
        self.assertEqual((found.main_branch, found.off), ("trunk", ("copy",)))
        self.assertEqual((found.limits["depth"], found.limits["inputs"]), (5, 6))
        self.assertEqual((found.modules, found.read_as), ({"engine": ("api.h",)}, {".shader": "cpp"}))
        self.assertIn("made/**", found.skip)
        self.assertEqual(found.accepted, {("deep_function", ("a.c", "f"))})

    def test_none(self):
        self.assertEqual(settings.load(self.folder), settings.Settings())

    def test_bad(self):
        for text, message in BAD.items():
            with self.subTest(text), self.assertRaisesRegex(settings.BadSettings, message):
                self.load(text)


if __name__ == "__main__":
    unittest.main()
