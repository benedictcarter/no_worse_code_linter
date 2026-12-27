"""Modules: folders that say which of their files others may use, and who uses the rest all the same.

Which file uses which is read from `#include "..."` in C and C++, from imports in Python, from relative imports in
JavaScript and TypeScript, and from `res://` paths and class names in GDScript. Other languages are not followed.
"""

import posixpath
import re
from collections import defaultdict
from pathlib import PurePosixPath

from noworse.finding import Finding
from noworse.nesting import statements
from noworse.paths import matches

INCLUDE = re.compile(r'#\s*include\s+"([^"]+)"')
RESOURCE = re.compile(r"""["']res://([^"']+)["']""")
SCRIPT_ENDINGS = ("", ".js", ".ts", ".tsx", ".jsx", ".mjs", ".cjs", ".mts", ".d.ts",
                  "/index.js", "/index.ts", "/index.tsx")
SCRIPT_IMPORT = {"from", "import", "require", "("}
COMPILED = re.compile(r"\.(js|mjs|cjs|jsx)$")


def find(sources, modules, all_paths):
    """One finding for each file outside a module that uses a file the module does not offer."""
    if not modules:
        return []
    links = Links(all_paths, sources)
    return [Finding("reach", (source.path, used), "", 1, source.path, f"uses {used}, which {home} does not offer")
            for source in sources for used in sorted(links.used_by(source))
            if (home := home_of(used, modules)) and home != home_of(source.path, modules)
            and not matches(used[len(home) + 1:], modules[home])]


def home_of(path, modules):
    """The innermost module a file is in, or none."""
    return max((home for home in modules if path.startswith(home + "/")), key=len, default=None)


class Links:
    """Finds the files that the names in a file stand for."""

    def __init__(self, paths, sources):
        self.paths = set(paths)
        self.by_name = defaultdict(list)
        for path in paths:
            self.by_name[PurePosixPath(path).name].append(path)
        self.by_class = {source.tokens[i + 1].text: source.path for source in sources if source.language == "gdscript"
                         for i, token in enumerate(source.tokens[:-1]) if token.text == "class_name"}

    def used_by(self, source):
        read = {"cpp": self._included, "python": self._imported, "gdscript": self._loaded, "javascript": self._required,
                "typescript": self._required, "tsx": self._required}.get(source.language)
        return (set(read(source)) if read else set()) - {source.path, None}

    def _ending(self, user, ending):
        """The file whose path ends like this. Of several, the one that shares most of its folders with the user."""
        fits = [path for path in self.by_name[PurePosixPath(ending).name] if ("/" + path).endswith("/" + ending)]
        return max(fits, key=lambda path: (len(posixpath.commonprefix([path, user])), path), default=None)

    def _included(self, source):
        folder = posixpath.dirname(source.path)
        for name in INCLUDE.findall("\n".join(token.text for token in source.tokens)):
            beside = posixpath.normpath(posixpath.join(folder, name))
            yield beside if beside in self.paths else self._ending(source.path, posixpath.normpath(name))

    def _loaded(self, source):
        for token in source.tokens:
            for path in RESOURCE.findall(token.text):
                yield self._ending(source.path, path)
            yield self.by_class.get(token.text)

    def _required(self, source):
        folder = posixpath.dirname(source.path)
        for before, token in zip(source.tokens, source.tokens[1:]):
            if before.text in SCRIPT_IMPORT and token.text[:2] in ('".', "'."):
                yield self._script(posixpath.normpath(posixpath.join(folder, token.text[1:-1])))

    def _script(self, path):
        """TypeScript names what a file will be compiled to, so `./a.js` can stand for `a.ts`."""
        spellings = [path + ending for ending in SCRIPT_ENDINGS]
        spellings += [COMPILED.sub(ending, path) for ending in (".ts", ".tsx")]
        return next((it for it in spellings if it in self.paths), None)

    def _imported(self, source):
        for package, names in python_imports(source):
            start = package.lstrip(".")
            folder = self._package_folder(source.path, len(package) - len(start))
            for name in names or [""]:
                yield self._python_file(source.path, folder, [part for part in [*start.split("."), name] if part])

    def _package_folder(self, path, dots):
        folder = PurePosixPath(path)
        for _ in range(dots):
            folder = folder.parent
        return str(folder) if dots else None

    def _python_file(self, user, folder, parts):
        """`a.b.c` can be a file, a package, or something inside the file `a.b`."""
        for length in (len(parts), len(parts) - 1):
            for ending in ("/".join(parts[:length]) + ".py", "/".join([*parts[:length], "__init__.py"])):
                path = posixpath.normpath(posixpath.join(folder, ending)) if folder else self._ending(user, ending)
                if length and path in self.paths:
                    return path
        return None


def python_imports(source):
    """(package, the names taken from it) for each import."""
    for statement in statements(source):
        words = [token.text for token in statement if token.text not in ("(", ")", "\\")]
        if words[:1] == ["import"]:
            yield from ((name, []) for name in _names(words[1:]))
        elif words[:1] == ["from"] and "import" in words:
            middle = words.index("import")
            yield "".join(words[1:middle]), _names(words[middle + 1:])


def _names(words):
    """The names in `a.b as c, d`, without what they are called afterwards."""
    listed = " ".join(words).split(",")
    return [name.split(" as ")[0].replace(" ", "") for name in listed if name.strip(" *")]
