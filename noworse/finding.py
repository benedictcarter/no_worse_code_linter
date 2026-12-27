"""What the linter can find, and which findings a change is to blame for."""

from collections import defaultdict
from typing import NamedTuple

HINTS = {
    "long_function": "name its steps as functions; what is decided stays at the top",
    "branchy_function": "find the one expression that is true in every case, or a table the cases index",
    "wide_function": "inputs that travel together are one thing: name it",
    "deep_function": "leave early on the test that guards the rest, or name the inner block as a function",
    "packed_line": "one step per line: give the parts names, or lines of their own",
    "wide_line": "break it where a reader would pause",
    "private_touch": "ask the owner for what you need, through something it offers",
    "copy": "keep one copy and have the others call it",
    "reach": "use what the module offers, or let it offer more on purpose",
}


class Finding(NamedTuple):
    """A rule broken at one place. `files` and `name` say which place, also after its line number has changed."""

    rule: str
    files: tuple
    name: str
    size: int
    where: str
    says: str
    text: str = ""

    @property
    def place(self):
        return self.rule, self.files, self.name


def made_worse(now, before):
    """(finding, its size before) for each finding of now that before did not hold at least as large.

    Where one place holds several, those with the same text and size are the same one, and the rest are paired by
    size, largest first. So a line that was edited but stays as wide as it was is not a new one.
    """
    old = defaultdict(list)
    for finding in before:
        old[finding.place].append(finding)
    left = [finding for finding in now if not _take_twin(finding, old[finding.place])]
    worse = []
    for finding in sorted(left, key=lambda it: -it.size):
        largest = max(old[finding.place], key=lambda it: it.size, default=None)
        if largest and largest.size >= finding.size:
            old[finding.place].remove(largest)
        else:
            worse.append((finding, largest.size if largest else None))
    return worse


def _take_twin(finding, candidates):
    for other in candidates:
        if (other.text, other.size) == (finding.text, finding.size):
            candidates.remove(other)
            return True
    return False
