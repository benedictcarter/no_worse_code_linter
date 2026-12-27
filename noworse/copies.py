"""The same code in two or more places.

Names and numbers may differ: what counts is the shape of the code. Only where there is little but numbers and texts do
these have to be the same, or every table would be a copy of every other. A copy is a run of tokens that cannot grow at
either end in all its places. It counts once its places together hold twice the smallest size, so two copies have to be
at least that long each, while a shorter piece counts if there are more of it. The first lines of a file look alike
everywhere: imports, the namespace, a few constants. They are left out.
"""

from collections import defaultdict

from noworse.finding import Finding

WINDOW = 32  # Tokens that have to be alike before two places are looked at any closer.
OPENINGS = ("import ", "from ", "#include", "using ", "use ", "require", "package ", "export *", "export {", "}",
            "namespace", "constexpr ", "//")


def find(sources, limits):
    """One finding for each group of files that share something, however many pieces it is."""
    by_path = {source.path: source for source in sources}
    shapes = {path: source.analysis.shapes for path, source in by_path.items()}
    shared = defaultdict(lambda: defaultdict(list))
    for block in blocks(shapes, limits["copy_tokens"]):
        if all(_only_opens(by_path[path], first, last) for path, first, last in block):
            continue
        holders = tuple(sorted({path for path, _, _ in block}))
        for path, first, last in block:
            shared[holders][path].append((first, last))
    return [_finding(holders, {path: _merged(spans) for path, spans in sorted(places.items())})
            for holders, places in shared.items()]


def _finding(holders, places):
    size = max(sum(last - first + 1 for first, last in spans) for spans in places.values())
    where = [f"{path}:{first}-{last}" for path, spans in places.items() for first, last in spans]
    says = f"{size} lines, the same at {', '.join(where)}"
    return Finding("copy", holders, "", size, where[0].rsplit("-", 1)[0], says)


def _only_opens(source, first, last):
    lines = [line.strip() for line in source.lines[first - 1:last] if line.strip()]
    return all(line.startswith(OPENINGS) for line in lines)


def _merged(spans):
    """The spans with those that overlap or touch made one."""
    out = []
    for first, last in sorted(spans):
        if out and first <= out[-1][1] + 1:
            out[-1] = (out[-1][0], max(out[-1][1], last))
        else:
            out.append((first, last))
    return out


def blocks(shapes, smallest):
    """Each copy as its places: (path, first line, last line). `shapes` holds the tokens of each path."""
    hashes = {path: _windows([shape.token for shape in row]) for path, row in shapes.items()}
    found = []
    for places, length in _longest_runs(hashes):
        tokens = length + WINDOW - 1
        if len(places) * tokens >= 2 * smallest:
            found.append([(path, shapes[path][i].line, shapes[path][i + tokens - 1].line) for path, i in places])
    return sorted(found)


def _longest_runs(hashes):
    """(places, how many windows long) for each run that is the same in all its places, and in no longer form."""
    waiting = [(places, 1) for places in _starts(hashes).values() if _begins_here(hashes, places)]
    while waiting:
        places, length = waiting.pop()
        groups = _continued(hashes, places, length)
        if len(groups) == 1:
            waiting.append((places, length + 1))
            continue
        yield places, length
        waiting.extend((group, length + 1) for group in groups if _begins_here(hashes, group))


def _windows(tokens):
    """One number for each run of tokens of that size. Equal runs have equal numbers."""
    return [hash(tuple(tokens[i:i + WINDOW])) for i in range(len(tokens) - WINDOW + 1)]


def _starts(hashes):
    """Where each window may start a run: not so soon after the same one that the two would share tokens."""
    found = defaultdict(list)
    for path, row in sorted(hashes.items()):
        last = {}
        for i, window in enumerate(row):
            if i - last.get(window, -WINDOW) >= WINDOW:
                found[window].append((path, i))
            last[window] = i
    return found


def _at(hashes, path, i):
    return hashes[path][i] if 0 <= i < len(hashes[path]) else None


def _begins_here(hashes, places):
    """Two places or more, that would not still be the same if they all began one window earlier."""
    before = {_at(hashes, path, i - 1) for path, i in places}
    return len(places) > 1 and (None in before or len(before) > 1)


def _continued(hashes, places, length):
    """The places grouped by the window that comes next. One that ends, or runs into the next, is a group of its own."""
    groups = defaultdict(list)
    for (path, i), (next_path, next_i) in zip(places, places[1:] + [(None, 0)]):
        meets_next = next_path == path and next_i - i < length + WINDOW
        window = None if meets_next else _at(hashes, path, i + length)
        groups[(path, i) if window is None else window].append((path, i))
    return list(groups.values())
