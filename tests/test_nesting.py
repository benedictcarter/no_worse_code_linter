"""How deep code nests, in each language it is measured in. Each case is (file name, code, the lines of its deepest nest)."""

import unittest

from noworse import nesting
from tests.helpers import source

CASES = {
    "nothing": ("a.c", "int f() { return 1; }", []),
    "loops in loops": ("a.c", "void f() {\n for (;;)\n  while (a)\n   do { g(); } while (b);\n}", [2, 3, 4]),
    "side by side is not deeper": ("a.c", "void f() {\n for (;;) g();\n for (;;) g();\n}", [2]),
    "else if goes on with its if": ("a.c", "void f() {\n if (a) g();\n else if (b) g();\n else if (c) g();\n else g();\n}", [2]),
    "an if inside an else is deeper": ("a.c", "void f() {\n if (a) g(); else {\n  if (b) g();\n }\n}", [2, 3]),
    "cases are no levels": ("a.c", "void f() {\n switch (a) {\n case 1:\n  if (b) g();\n case 2: break;\n }\n}", [2, 4]),
    "expressions are no levels": ("a.c", "int f() {\n if (a && b || c) return a ? b : c;\n return 0;\n}", [2]),
    "two on one line": ("a.c", "void f() {\n if (a) for (;;) g();\n}", [2, 2]),
    "after a do": ("a.c", "void f() {\n do g(); while (a);\n if (b) g();\n}", [2]),
    "inside a lambda": ("a.cpp", "void f() {\n for (auto x : xs)\n  run([&] {\n   if (x) g();\n  });\n}", [2, 4]),
    "constexpr and likely": ("a.cpp", "void f() {\n if constexpr (a) [[likely]] {\n  if (b) g();\n }\n}", [2, 3]),
    "one branch of an #if": ("a.cpp", "void f() {\n#if A\n if (a) {\n#else\n if (b) {\n#endif\n  if (c) g();\n }\n if (d) g();\n}", [3, 7]),
    "never the branch of an #if 0": ("a.cpp", "void f() {\n#if 0\n if (a) {\n#else\n if (b) {\n#endif\n  g(); }\n}", [5]),
    "words in texts and comments": ("a.cpp", 'void f() {\n // if (a) {\n g("if (a) {"); /* for (;;) { */\n}', []),
    "java": ("A.java", "class A { void f() {\n for (var x : xs) {\n  try { if (x) g(); } catch (E e) { }\n }\n}}", [2, 3]),
    "csharp": ("a.cs", "class A { void f() {\n foreach (var x in xs)\n  if (x) g();\n var y = x switch { 1 => 2 };\n}}", [2, 3]),
    "php": ("a.php", "<?php\nfunction f() {\n foreach ($a as $b) {\n  if ($b) g(); elseif ($c) h();\n }\n}", [3, 4]),
    "javascript without semicolons": ("a.js", "function f() {\n if (a) g()\n if (b) g()\n for (const x of y)\n  h(x)\n while (c) g()\n}", [2]),
    "javascript goes on in the next line": ("a.js", "function f() {\n if (a)\n  g()\n   .then(x => { if (x) h() })\n}", [2, 4]),
    "javascript names that are no loops": ("a.js", "f({ if: 1, for: 2 }); a.if(b); Symbol.for(c); s.match(d);", []),
    "javascript texts with values in them": ("a.js", "function f() {\n if (a) {\n  g(`b ${c} d ${e(`${h}`)}`)\n  if (i) g()\n }\n}", [2, 4]),
    "typescript": ("a.ts", "async function f(a: A) {\n for await (const x of y) {\n  if (x) { g(); }\n }\n}", [2, 3]),
    "kotlin": ("a.kt", "fun f() {\n when {\n  a -> if (b) g() else h()\n  else -> g()\n }\n if (c) g()\n}", [2, 3]),
    "go": ("a.go", "func f() {\n if b := g(a); b {\n  for _, x := range []int{1, 2} {\n   h(x)\n  }\n }\n}", [2, 3]),
    "rust": ("a.rs", "impl A for B {\n fn f() {\n  if let P { x } = p {\n   match x { 1 => loop {}, _ => {} }\n  }\n }\n}", [3, 4, 4]),
    "swift": ("a.swift", "func f(for x: Int) {\n g(for: x)\n if a {\n  repeat { h() } while b\n } else if c { h() }\n}", [3, 4]),
    "r": ("a.r", "f <- function(x) {\n if (x) g()\n for (i in x) {\n  if (i) g()\n }\n}", [3, 4]),
    "python": ("a.py", "def f():\n    for a in b:\n        if a:\n            g()\n        elif c:\n            while d:\n                g()\n    if e: g()\n", [2, 3, 6]),
    "python across lines": ("a.py", "def f():\n    if (a and\n        b\n    ):\n        for c in d:\n            g([e for e in c\n               if e])\n", [2, 5]),
    "python names called match": ("a.py", "def f():\n    match = g()\n    match.h()\n    match a:\n        case 1:\n            if b: g()\n", [4, 6]),
    "python after a text it reads wrongly": ("a.py", "def f():\n    a = [f'{b['c']}']\n    return a\ndef g():\n    if a:\n        if b: h()\n", [5, 6]),
    "gdscript": ("a.gd", "func f():\n\tfor i in 3:\n\t\tif i == 1:\n\t\t\tpass\n\t\telse:\n\t\t\tmatch i:\n\t\t\t\t_: pass\n", [2, 3, 6]),
    "gdscript function as an argument": ("a.gd", "func f():\n\tif a:\n\t\tb.connect(func(x):\n\t\t\tif x: g())\n\tif c: g()\n", [2, 4]),
}


class Nesting(unittest.TestCase):
    def test_each_language(self):
        for name, (path, text, expected) in CASES.items():
            with self.subTest(name):
                found = nesting.levels(source(path, text))
                self.assertEqual(nesting.deepest(found, range(1, 100)), expected)

    def test_unfinished_code_is_no_error(self):
        for path, text, _ in CASES.values():
            for end in range(0, len(text), 3):
                nesting.levels(source(path, text[:end]))
                nesting.levels(source(path, text[end:]))


if __name__ == "__main__":
    unittest.main()
