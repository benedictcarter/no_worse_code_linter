"""Measures a project before and after a change, and says what the change made worse. Or lists everything there is."""

from collections import Counter

from noworse import copies, functions, lines, modules, private
from noworse.finding import made_worse
from noworse.project import in_commit, in_folder
from noworse.source import Unreadable

IN_ONE_FILE = (functions, lines, private)
SEARCHED_FOR_COPIES = 300  # Files. More would take too long to be done before every commit.


class Gate:
    def __init__(self, settings):
        self.settings = settings
        self.unreadable = set()

    def since(self, git, commit):
        """What is worse in the folder now than it was in that commit."""
        now = in_folder(git.root, git.paths(), self.settings)
        before = in_commit(git, commit, self.settings, git.moved(commit))
        return self.worse(now, before, git.changed(commit))

    def staged(self, git):
        """What is worse in what is staged than in the last commit. A merge brings the work of others, so it passes."""
        if git.is_merging():
            return []
        last, index = git.last_commit(), git.staged()
        before = in_commit(git, last, self.settings, git.moved(last, index))
        return self.worse(in_commit(git, index, self.settings), before, git.changed(last, index))

    def worse(self, now, before, changed):
        """The state before is only measured where there is something to compare it with."""
        found = []
        for measure in (self.in_files, self.shared, self.reaches):
            here = measure(now, changed)
            found += made_worse(here, measure(before, changed)) if here else []
        return found

    def scan(self, project, is_inside):
        """Everything that can be found in some of the files, new or old."""
        names = {path for path in project.paths if is_inside(path)}
        return [*self.in_files(project, names), *self.shared(project, names), *self.reaches(project, names)]

    def in_files(self, project, names):
        found = []
        for source in self.readable(project.sources(names.__contains__)):
            for rules in IN_ONE_FILE:
                found += rules.find(source, self.settings.limits)
        return self.wanted(found, project, names)

    def shared(self, project, names):
        paths = [project.name_now(path) for path in project.paths]
        if "copy" in self.settings.off or not names.intersection(paths):
            return []
        near = tuple(_near(paths, names.intersection(paths)))
        sources = self.readable(project.sources(lambda path: path.startswith(near)))
        return self.wanted(copies.find(sources, self.settings.limits), project, names)

    def reaches(self, project, names):
        if not self.settings.modules:
            return []
        found = modules.find(self.readable(project.sources(_any)), self.settings.modules, project.paths)
        return self.wanted(found, project, names)

    def wanted(self, found, project, names):
        """The findings under the names their files have now, without those nobody asked for or somebody accepted."""
        out = []
        for finding in found:
            finding = finding._replace(files=tuple(map(project.name_now, finding.files)))
            is_asked_for = finding.rule not in self.settings.off and names.intersection(finding.files)
            if is_asked_for and not self.accepts(finding):
                out.append(finding)
        return out

    def accepts(self, finding):
        """A whole file can be accepted for a rule, or one place in it."""
        places = {finding.files, (*finding.files, finding.name), *((path,) for path in finding.files)}
        return any((finding.rule, place) in self.settings.accepted for place in places)

    def readable(self, sources):
        good = []
        for source in sources:
            try:
                source.analysis
                good.append(source)
            except Unreadable as problem:
                self.unreadable.add(str(problem))
        return good


def _near(paths, names):
    """The widest folder around each of these files that does not hold too many. In a small project that is all."""
    held = Counter(folder for path in paths for folder in _folders(path))
    return {next((folder for folder in _folders(name) if held[folder] <= SEARCHED_FOR_COPIES), _folders(name)[-1])
            for name in names}


def _folders(path):
    """The folders a file is in, the top one first: "", "a/", "a/b/"."""
    parts = path.split("/")[:-1]
    return ["".join(part + "/" for part in parts[:depth]) for depth in range(len(parts) + 1)]


def _any(path):
    return True
