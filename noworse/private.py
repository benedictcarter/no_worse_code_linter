"""Places that use what somebody else keeps to themselves.

In Python, GDScript, JavaScript and TypeScript a name like `_this` is private by habit only, and nothing stops
`other._this`. A name the file also uses as its own is left out: comparing two of a kind is no reach into another's
insides. In C++ it is `friend` that lets somebody in, and operators are the one place where that is the custom.
"""

import re
from collections import defaultdict

from noworse.finding import Finding

BY_HABIT = {"python", "gdscript", "javascript", "typescript", "tsx"}
PRIVATE = re.compile(r"_[A-Za-z]\w*")
IMPORTS = {"import", "from"}
ITSELF = {"self", "this", "super", "cls"}
OFFERED_ANYWAY = {"_replace", "_asdict", "_fields", "_make", "_field_defaults"}  # By Python's named tuples.


def find(source, limits):
    if source.language in BY_HABIT:
        return _touches(source)
    return _friends(source) if source.language == "cpp" else []


def _touches(source):
    own, touched = set(OFFERED_ANYWAY), defaultdict(list)
    first = None
    for i, token in enumerate(source.tokens):
        if i == 0 or token.line > source.tokens[i - 1].last_line:
            first = token.text
        if not PRIVATE.fullmatch(token.text) or first in IMPORTS:
            continue
        holder = _holder(source.tokens, i)
        if holder is None or holder in ITSELF:
            own.add(token.text)
        else:
            touched[token.text].append((f"{holder}.{token.text}", token.line))
    return [_finding(source, name, places) for name, places in touched.items() if name not in own]


def _holder(tokens, i):
    """Whose name it is in `holder.name` or `holder().name`, or none where it stands alone."""
    if i < 2 or not tokens[i - 1].text.endswith("."):
        return None
    if tokens[i - 2].text == ")" and i > 3 and tokens[i - 3].text == "(":
        return tokens[i - 4].text
    return tokens[i - 2].text


def _friends(source):
    found = defaultdict(list)
    for i, token in enumerate(source.tokens):
        if token.text == "friend":
            words = _until_end(source.tokens, i)
            if "operator" not in words:
                found[" ".join(words)].append((" ".join(words), token.line))
    return [_finding(source, words, places) for words, places in found.items()]


def _until_end(tokens, i):
    words = []
    while i < len(tokens) and tokens[i].text not in (";", "{"):
        words.append(tokens[i].text)
        i += 1
    return words


def _finding(source, name, places):
    """`places` holds what is written there and the line, for each time it is."""
    lines = defaultdict(list)
    for written, line in places:
        lines[written].append(str(line))
    says = "; ".join(f"{written} on line {', '.join(at)}" for written, at in lines.items())
    return Finding("private_touch", (source.path,), name, len(places), f"{source.path}:{places[0][1]}", says)
