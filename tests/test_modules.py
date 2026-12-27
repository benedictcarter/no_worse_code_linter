"""Who uses what of a module, in each language that is followed."""

import unittest

from noworse import modules
from tests.helpers import source

ENGINE = {"engine": ("api.*", "public/**")}
CASES = {
    "c": ("game/a.c", '#include "engine/api.h"\n#include "engine/inner.h"\n#include <inner.h>\n', "engine/inner.h"),
    "c by its name alone": ("game/a.c", '#include "inner.h"\n', "engine/inner.h"),
    "python": ("game/a.py", "from engine import api\nfrom engine.inner import (x,\n    y as z)\n", "engine/inner.py"),
    "python package": ("game/a.py", "import engine.inner as it, os\n", "engine/inner.py"),
    "python from beside": ("game/a.py", "from ..engine import inner, api\n", "engine/inner.py"),
    "javascript": ("game/a.js", "import x from '../engine/api.js'\nimport { y } from '../engine/inner.js'\n", "engine/inner.js"),
    "javascript require": ("game/a.js", "const x = require('../engine/inner')\n", "engine/inner.js"),
    "typescript": ("game/a.ts", "import { x } from '../engine/typed.js';\n", "engine/typed.ts"),
    "gdscript": ("game/a.gd", 'const A = preload("res://engine/inner.gd")\nconst B = preload("res://engine/api.gd")\n', "engine/inner.gd"),
    "gdscript class": ("game/a.gd", "var a: InnerThing\n", "engine/inner.gd"),
}
PATHS = ["engine/api.h", "engine/inner.h", "engine/api.py", "engine/inner.py", "engine/api.js", "engine/inner.js",
         "engine/typed.ts", "engine/api.gd", "engine/inner.gd", "engine/public/deep/x.h", "engine/parts/own.h"]


class Modules(unittest.TestCase):
    def reached(self, path, text, declared=None):
        given = [source(path, text), source("engine/inner.gd", "class_name InnerThing\n")]
        return [it.files for it in modules.find(given, declared or ENGINE, [*PATHS, path])]

    def test_each_language(self):
        for name, (path, text, used) in CASES.items():
            with self.subTest(name):
                self.assertEqual(self.reached(path, text), [(path, used)])

    def test_what_is_offered_and_what_is_its_own(self):
        self.assertEqual(self.reached("game/a.c", '#include "engine/public/deep/x.h"\n'), [])
        self.assertEqual(self.reached("engine/b.c", '#include "inner.h"\n'), [])

    def test_a_module_inside_a_module(self):
        declared = {**ENGINE, "engine/parts": ()}
        self.assertEqual(self.reached("engine/b.c", '#include "parts/own.h"\n', declared), [("engine/b.c", "engine/parts/own.h")])


if __name__ == "__main__":
    unittest.main()
