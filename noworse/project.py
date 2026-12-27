"""The code of a project at one moment: as it is in the folder now, or as it was in a commit."""

from pathlib import Path

from noworse.paths import matches
from noworse.source import Reading, source


class Project:
    def __init__(self, paths, read, settings, moved=None):
        """`read` gives {path: bytes} for some paths. `moved` tells what the files are called now, if that changed."""
        self.reading = Reading(settings.read_as)
        self.paths = [path for path in paths if self.reading.extension(path) and not matches(path, settings.skip)]
        self._read = read
        self._moved = moved or {}
        self._sources = {}

    def name_now(self, path):
        return self._moved.get(path, path)

    def sources(self, wanted):
        """The files whose name now is wanted, each read only once."""
        paths = [path for path in self.paths if wanted(self.name_now(path))]
        missing = [path for path in paths if path not in self._sources]
        for path, data in self._read(missing).items():
            self._sources[path] = source(path, _text(data), self.reading.extension(path))
        return [self._sources[path] for path in paths if path in self._sources]


def in_folder(root, paths, settings):
    def read(wanted):
        return {path: Path(root, path).read_bytes() for path in wanted}

    return Project([path for path in paths if Path(root, path).is_file()], read, settings)


def in_commit(git, commit, settings, moved=None):
    def read(wanted):
        return git.texts_at(commit, wanted) if wanted else {}

    return Project(git.paths_at(commit), read, settings, moved)


def _text(data):
    return data.decode("utf-8", "replace").removeprefix("\ufeff").replace("\r\n", "\n")
