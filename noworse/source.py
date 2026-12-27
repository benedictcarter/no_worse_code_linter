"""One file of code: its text, its tokens and its functions, each worked out once and only when asked for."""

import re
from functools import cached_property, lru_cache
from pathlib import PurePosixPath
from typing import NamedTuple

import lizard
import lizard_languages
from lizard_ext.duplicate_unified_tokens import NestingStackWithUnifiedTokens

READ_AS = {
    ".cu": "cpp", ".cl": "cpp", ".inl": "cpp", ".ipp": "cpp", ".tpp": "cpp", ".ino": "cpp", ".hxx": "cpp",
    ".glsl": "cpp", ".vert": "cpp", ".frag": "cpp", ".comp": "cpp", ".geom": "cpp", ".hlsl": "cpp", ".metal": "cpp",
    ".gdshader": "cpp", ".gdshaderinc": "cpp", ".pyi": "py", ".mts": "ts", ".cts": "ts",
}
NAME = re.compile(r"[^\W\d][\w$]*|\$[\w$]*")


class Token(NamedTuple):
    text: str
    line: int
    last_line: int
    spaced: bool  # Blank on both sides, which tells `a < b` from `list<int>`.


class Unreadable(Exception):
    pass


class Reading:
    """Which files are code, and as what they are read."""

    def __init__(self, read_as=()):
        self.read_as = {**READ_AS, **dict(read_as)}

    def extension(self, path):
        """The extension a file is read by, the longest one that fits, or none if it is not code."""
        suffixes = PurePosixPath(path).suffixes
        endings = ["".join(suffixes[i:]) for i in range(len(suffixes))]
        for ending in endings:
            if ending in self.read_as:
                return self.read_as[ending]
        known = suffixes and lizard_languages.get_reader_for("x" + suffixes[-1])
        return suffixes[-1][1:] if known else None


class KeepShapes:
    """A step for lizard that keeps all tokens with their lines, names and numbers made alike."""

    def __call__(self, tokens, reader):
        shapes = reader.context.decorate_nesting_stack(NestingStackWithUnifiedTokens)
        for token in tokens:
            shapes.enqueue_token(token, reader.context.current_line)
            yield token
        reader.context.fileinfo.shapes = shapes.unified_tokens


class Source:
    def __init__(self, path, text, extension):
        self.path = path
        self.text = text
        self.alias = "x." + extension
        self.reader = lizard_languages.get_reader_for(self.alias)
        self.language = self.reader.language_names[0].lower()

    @cached_property
    def lines(self):
        return self.text.split("\n")

    @cached_property
    def tokens(self):
        """Its tokens without blanks and comments."""
        raw, line = [], 1
        for text in self.reader.generate_tokens(self.text):
            raw.append((text, line, line + text.count("\n")))
            line += text.count("\n")
        blank = [not text.strip() for text, _, _ in raw]
        around = [True, *blank, True]
        return [Token(*token, around[i] and around[i + 2]) for i, token in enumerate(raw)
                if not blank[i] and self.reader.get_comment_from_token(token[0]) is None]

    @cached_property
    def analysis(self):
        """What lizard says about it: its functions, and the shapes of its tokens that copies are found by."""
        analyzer = lizard.FileAnalyzer(lizard.get_extensions([KeepShapes()]))
        try:
            return analyzer.analyze_source_code(self.alias, self.text)
        except Exception as error:
            raise Unreadable(f"{self.path}: {error!r}") from error

    @property
    def functions(self):
        return self.analysis.function_list


@lru_cache(maxsize=None)
def source(path, text, extension):
    """The same object for the same file, so what a change left alone is not measured twice."""
    return Source(path, text, extension)


def is_name(token):
    return NAME.fullmatch(token) is not None
