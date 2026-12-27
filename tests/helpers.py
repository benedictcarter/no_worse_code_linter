"""Small pieces of made-up code, and a git repository to put them in."""

import subprocess
import tempfile
import unittest
from pathlib import Path

from noworse.gate import Gate
from noworse.git import Git
from noworse.settings import Settings
from noworse.source import Reading, Source


def source(path, text):
    return Source(path, text, Reading().extension(path))


def long_function(name, lines):
    return f"int {name}() {{\n" + "".join(f"  {name}_{i}();\n" for i in range(lines - 3)) + "  return 0;\n}\n"


def nested(name, levels):
    opening = "".join("  " * i + "  if (a) {\n" for i in range(levels))
    closing = "".join("  " * i + "  }\n" for i in reversed(range(levels)))
    return f"void {name}(int a) {{\n{opening}{'  ' * levels}  go();\n{closing}}}\n"


def work(name, lines, thing="it", number=1):
    """The same steps under any name, on any thing."""
    steps = [f"  {thing}.part{i} = go({thing}, {thing}) + low[{thing}] - {number};\n" for i in range(lines)]
    return f"int {name}(int {thing}) {{\n{''.join(steps)}  return {thing};\n}}\n"


class InRepository(unittest.TestCase):
    """Each test gets an empty repository of its own."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.run_git("init", "-q", "-b", "main")
        self.git = Git(self.folder)

    def run_git(self, *words):
        who = ("-c", "user.name=test", "-c", "user.email=test@example.invalid", "-c", "commit.gpgsign=false")
        done = subprocess.run(["git", *who, *words], cwd=self.folder, capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr)
        return done.stdout.strip()

    def write(self, files):
        for name, text in files.items():
            path = self.folder / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8", newline="\n")

    def commit(self, files=()):
        self.write(dict(files))
        self.run_git("add", "-A")
        self.run_git("commit", "-q", "--allow-empty", "--no-verify", "-m", "a step")
        return self.run_git("rev-parse", "HEAD")

    def worse_since(self, commit, settings=None):
        return self.brief(Gate(settings or Settings()).since(self.git, commit))

    def worse_staged(self, settings=None):
        return self.brief(Gate(settings or Settings()).staged(self.git))

    @staticmethod
    def brief(found):
        """(rule, its files, its name, the size, the size before), in a fixed order."""
        return sorted(((it.rule, *it.files, it.name, it.size, before) for it, before in found), key=str)
