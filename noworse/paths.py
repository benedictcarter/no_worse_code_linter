"""Patterns for paths, the way .gitignore writes them: `*` stays in one folder, `**` goes through any number."""

import re
from functools import cache

PARTS = re.compile(r"\*\*/|\*\*|\*|\?|[^*?]+")
MEANS = {"**/": "(?:.*/)?", "**": ".*", "*": "[^/]*", "?": "[^/]"}


def matches(path, patterns):
    return any(_regex(pattern).fullmatch(path) for pattern in patterns)


@cache
def _regex(pattern):
    if pattern.endswith("/"):
        pattern += "**"
    return re.compile("".join(MEANS.get(part) or re.escape(part) for part in PARTS.findall(pattern)))
