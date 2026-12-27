"""The command. Exits with 1 if something got worse, and with 2 if it could not do its work."""

import argparse
import sys
from pathlib import Path

from noworse import __version__, nesting, settings
from noworse.finding import HINTS
from noworse.gate import Gate
from noworse.git import Git, GitProblem
from noworse.project import in_folder

SHOWN = 10
ABOUT = """Finds what a change made worse. Without anything else, that is everything since the work left the main
branch, committed or not."""


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    asked = _parser().parse_args()
    try:
        sys.exit(_scan(asked) if asked.scan is not None else _check(asked))
    except (GitProblem, settings.BadSettings) as problem:
        print(f"noworse: {problem}", file=sys.stderr)
        sys.exit(2)


def _parser():
    parser = argparse.ArgumentParser(prog="noworse", description=ABOUT)
    what = parser.add_mutually_exclusive_group()
    what.add_argument("--since", metavar="COMMIT", help="what got worse since that commit")
    what.add_argument("--staged", action="store_true", help="what is worse in what is staged: for a commit hook")
    what.add_argument("--scan", metavar="PATH", nargs="?", const=".", help="everything there is to find, new or old")
    parser.add_argument("--all", action="store_true", help=f"list every finding, not only the worst {SHOWN} of a kind")
    parser.add_argument("--version", action="version", version=__version__)
    return parser


def _check(asked):
    git = Git(".")
    chosen = settings.load(git.root)
    gate = Gate(chosen)
    found = gate.staged(git) if asked.staged else gate.since(git, asked.since or git.start_of_work(chosen.main_branch))
    _tell([(finding, f"was {before}" if before else "new") for finding, before in found], gate, asked.all)
    return 1 if found else 0


def _scan(asked):
    root, paths = _files(asked.scan)
    chosen = settings.load(root)
    gate = Gate(chosen)
    project = in_folder(root, paths, chosen)
    folder = Path(asked.scan).resolve().relative_to(Path(root).resolve())
    found = gate.scan(project, lambda path: Path(path).is_relative_to(folder))
    _tell([(finding, "") for finding in found], gate, asked.all)
    languages = {source.language for source in project.sources(lambda path: True)}
    flat = [language for language in languages if not nesting.is_measured(language)]
    if flat:
        print(f"How deep functions nest is not measured in {', '.join(sorted(flat))}.")
    return 0


def _files(path):
    """The top folder and its files: those git does not ignore, or simply all of them where there is no git."""
    folder = Path(path) if Path(path).is_dir() else Path(path).parent
    try:
        git = Git(folder)
        return git.root, git.paths()
    except GitProblem:
        return folder, [file.relative_to(folder).as_posix() for file in sorted(folder.rglob("*")) if file.is_file()]


def _tell(rows, gate, everything):
    for problem in sorted(gate.unreadable):
        print(f"could not read {problem}", file=sys.stderr)
    for rule in HINTS:
        hits = sorted((row for row in rows if row[0].rule == rule), key=lambda row: (-row[0].size, row[0].where))
        if hits:
            _tell_rule(rule, hits, len(hits) if everything else SHOWN)
    if not rows:
        print("nothing found")


def _tell_rule(rule, hits, most):
    print(f"{rule}: {HINTS[rule]}")
    for finding, before in hits[:most]:
        print(f"  {finding.where}  {finding.says}" + (f"  ({before})" if before else ""))
    if len(hits) > most:
        print(f"  and {len(hits) - most} more, see --all")
