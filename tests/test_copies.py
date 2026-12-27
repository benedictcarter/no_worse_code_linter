"""What counts as a copy."""

import random
import unittest

from noworse import copies
from noworse.settings import LIMITS
from tests.helpers import source, work


def found(files):
    return [(it.files, it.size) for it in copies.find([source(*file) for file in files.items()], LIMITS)]


def function(dice, name):
    terms = ["a", "b", "c", "f(a)", "g(b, c)", "h.x", "k[a]"]
    rows = []
    for _ in range(8):
        sign = dice.choice(" + , - , * , / ".split(","))
        rows.append(f"  {dice.choice(terms)} = {sign.join(dice.choices(terms, k=4))};\n")
    return f"void {name}(int a) {{\n{''.join(rows)}}}\n"


class Copies(unittest.TestCase):
    def test_other_names_and_numbers_are_still_a_copy(self):
        self.assertEqual(found({"a.c": work("f", 9), "b.c": work("g", 9, "that", 5)}), [(("a.c", "b.c"), 12)])

    def test_tables_with_other_numbers_are_none(self):
        tables = [f"int t[] = {{{', '.join(str(i * factor) for i in range(90))}}};\n" for factor in (3, 4)]
        self.assertEqual(found({"a.c": tables[0], "b.c": tables[1]}), [])
        self.assertEqual(len(found({"a.c": tables[0], "b.c": tables[0]})), 1)

    def test_two_places_in_one_file(self):
        self.assertEqual(found({"a.c": work("f", 9) + "int between = 0;\n" + work("g", 9)}), [(("a.c",), 24)])

    def test_too_short_for_two_but_not_for_five(self):
        short = "int f(int a) {\n  a = b[1] + c(2);\n  d = a * b[2] - c(3);\n  return d;\n}\n"
        self.assertEqual(found({f"{i}.c": short for i in range(2)}), [])
        self.assertEqual([len(files) for files, _ in found({f"{i}.c": short for i in range(5)})], [5])

    def test_lists_of_imports_are_no_copies(self):
        names = "".join(f"from package.part{i} import name{i}, other{i}\n" for i in range(20))
        self.assertEqual(found({"a.py": names, "b.py": names}), [])

    def test_beginnings_of_files_are_no_copies(self):
        def begin(name):
            constants = [f"constexpr Rgb k{name}{i} = hex({i});\n" for i in range(20)]
            return '#include "a/b.h"\n#include "a/c.h"\n\nnamespace a::b {\nnamespace {\n\n' + "".join(constants)

        self.assertEqual(found({"a.cpp": begin("Left"), "b.cpp": begin("Right")}), [])

    def test_order_and_strangers_make_no_difference(self):
        dice = random.Random(1)
        shared = [function(dice, f"shared{i}") for i in range(6)]
        files = {f"{i}.c": "".join(dice.sample(shared, 2)) + function(dice, f"own{i}") for i in range(12)}
        expected = sorted(found(files))
        self.assertGreater(len(expected), 5)
        mixed = list(files.items())
        dice.shuffle(mixed)
        self.assertEqual(sorted(found(dict(mixed))), expected)
        self.assertEqual(sorted(found({**files, "x.c": function(dice, "alone")})), expected)


if __name__ == "__main__":
    unittest.main()
