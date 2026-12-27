"""What a project can set for itself, in a file called noworse.toml in its top folder. Everything has a default."""

import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from noworse.finding import HINTS

FILE = "noworse.toml"
LIMITS = {
    "function_lines": 60,
    "decisions": 15,
    "inputs": 6,
    "depth": 3,
    "line_width": 120,
    "line_steps": 10,
    "copy_tokens": 70,
}
SKIP = ("**/node_modules/**", "**/third_party/**", "**/vendor/**", "**/*.min.js")
KNOWN = {"main_branch", "off", "limits", "files", "module", "accept"}


class BadSettings(Exception):
    pass


@dataclass
class Settings:
    main_branch: str = ""
    off: tuple = ()
    limits: dict = field(default_factory=lambda: dict(LIMITS))
    skip: tuple = SKIP
    read_as: dict = field(default_factory=dict)
    modules: dict = field(default_factory=dict)    # The folder of each module, and what it offers.
    accepted: set = field(default_factory=set)     # (rule, where) of findings somebody has said yes to.


def load(folder):
    path = Path(folder, FILE)
    if not path.is_file():
        return Settings()
    try:
        return _settings(tomllib.loads(path.read_text(encoding="utf-8")))
    except (tomllib.TOMLDecodeError, BadSettings) as error:
        raise BadSettings(f"{FILE}: {error}") from error


def _settings(given):
    _only(given, KNOWN, "the file")
    files = _only(given.get("files", {}), {"skip", "read_as"}, "[files]")
    limits = _only(given.get("limits", {}), LIMITS, "[limits]")
    for name, limit in limits.items():
        if type(limit) is not int or limit < 1:
            raise BadSettings(f"the limit {name} has to be a whole number, 1 or more")
    return Settings(
        main_branch=given.get("main_branch", ""),
        off=tuple(_only(given.get("off", []), HINTS, "off")),
        limits={**LIMITS, **limits},
        skip=(*SKIP, *files.get("skip", [])),
        read_as=files.get("read_as", {}),
        modules=dict(_module(row) for row in given.get("module", [])),
        accepted={_accepted(row) for row in given.get("accept", [])},
    )


def _only(given, known, where):
    """What was given, if every name in it is known. A name with a typo should not just do nothing."""
    unknown = [name for name in given if name not in known]
    if unknown:
        raise BadSettings(f"{where} cannot have {unknown[0]!r}. It can have: {', '.join(sorted(known))}")
    return given


def _module(row):
    _only(row, {"folder", "offers"}, "[[module]]")
    if "folder" not in row:
        raise BadSettings("a [[module]] needs its folder")
    return row["folder"].strip("/"), tuple(row.get("offers", []))


def _accepted(row):
    _only(row, {"rule", "at", "why"}, "[[accept]]")
    if row.get("rule") not in HINTS or not row.get("at"):
        raise BadSettings("an [[accept]] needs the rule it is about, and at: the file, or [file, name]")
    if not row.get("why"):
        raise BadSettings(f"an [[accept]] needs its why, and the one for {row['at']} has none")
    at = row["at"]
    return row["rule"], (at,) if isinstance(at, str) else tuple(at)
