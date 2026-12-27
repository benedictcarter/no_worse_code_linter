"""The rules that look at one file: functions, lines and private names."""

import unittest

from noworse import functions, lines, private
from noworse.settings import LIMITS
from tests.helpers import long_function, nested, source


def found(rules, path, text, **limits):
    return [(it.rule, it.name, it.size) for it in rules.find(source(path, text), {**LIMITS, **limits})]


class Functions(unittest.TestCase):
    def test_a_limit_itself_is_fine(self):
        self.assertEqual(found(functions, "a.c", long_function("f", 60)), [])
        self.assertEqual(found(functions, "a.c", long_function("f", 61)), [("long_function", "f", 61)])

    def test_decisions(self):
        text = "int f(int a) {\n" + "  if (a) g();\n" * 15 + "}\n"
        self.assertEqual(found(functions, "a.c", text), [("branchy_function", "f", 16)])

    def test_the_object_itself_is_no_input(self):
        text = "class A:\n    def f(self, a, b):\n        return a\n"
        self.assertEqual(found(functions, "a.py", text, inputs=1), [("wide_function", "f", 2)])

    def test_depth_says_where(self):
        [deep] = functions.find(source("a.c", nested("f", 4)), LIMITS)
        self.assertIn("4 levels deep, opening on lines 2, 3, 4, 5", deep.says)

    def test_an_inner_function_answers_for_itself(self):
        inner = "function inner() {\n if (b) { if (c) { d(); } }\n}\n"
        text = f"function outer() {{\n if (a) {{\n{inner} }}\n}}\n"
        self.assertEqual(found(functions, "a.js", text, depth=1), [("deep_function", "inner", 2)])


class Lines(unittest.TestCase):
    def steps(self, path, line):
        return max(lines.steps_by_line(source(path, line).tokens).values())

    def test_what_counts_as_a_step(self):
        for path, line, steps in [
            ("a.c", "x = f(a) + g(b) * 2;", 5),
            ("a.c", "if (a && !b) { return c; }", 2),
            ("a.c", "for (int i = 0; i < n; ++i) go(i);", 5),
            ("a.cpp", "std::vector<int> f(const Thing& a, Thing* b);", 1),
            ("a.cpp", "a < b; a * b; a & b;", 3),
            ("a.py", "x = -1", 1),
            ("a.py", "x = a and b or not c", 3),
            ("a.py", "names = ['a', 'b', 'c', 'd', 1, 2, 3]  # f(a) + g(b)", 1),
            ("a.js", "const x = a ?? b, y = c === d ? 'e + f(g)' : h;", 5),
        ]:
            with self.subTest(line):
                self.assertEqual(self.steps(path, line), steps)

    def test_packed(self):
        line = "a = f(b) + g(c); d = h(a) - 1; if (d > a) k(d);"
        self.assertEqual(found(lines, "a.c", line, line_steps=9), [("packed_line", "", 10)])
        self.assertEqual(found(lines, "a.c", line, line_steps=10), [])

    def test_wide(self):
        self.assertEqual(found(lines, "a.c", "// " + "x" * 118), [("wide_line", "", 121)])
        self.assertEqual(found(lines, "a.c", "// " + "x" * 117), [])
        self.assertEqual(found(lines, "a.c", "// https://example.com/" + "x" * 118), [])


class Private(unittest.TestCase):
    def names(self, path, text):
        return [(name, size) for _, name, size in found(private, path, text)]

    def test_somebody_elses(self):
        self.assertEqual(self.names("a.py", "a._b = 1\nc._b = 2\nd()._e\n"), [("_b", 2), ("_e", 1)])
        self.assertEqual(self.names("a.js", "a?._b; a.c._d();"), [("_b", 1), ("_d", 1)])
        self.assertEqual(self.names("a.gd", "func f(a):\n\ta._b._c = 0\n"), [("_b", 1), ("_c", 1)])

    def test_its_own(self):
        self.assertEqual(self.names("a.py", "self._a; super()._b; cls._c; a.__class__; a._replace(b=1)\n"), [])
        self.assertEqual(self.names("a.py", "def __eq__(self, other):\n    return self._a == other._a\n"), [])
        self.assertEqual(self.names("a.py", "from a._b import c\nimport d._e\n"), [])

    def test_friends(self):
        text = "class A { friend class B; friend bool operator==(A, A); };"
        self.assertEqual(self.names("a.h", text), [("friend class B", 1)])

    def test_enforced_elsewhere(self):
        self.assertEqual(self.names("a.cs", "a._b = 1;"), [])


if __name__ == "__main__":
    unittest.main()
