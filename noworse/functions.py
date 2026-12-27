"""Functions that are too long, decide too much, take too many inputs or nest too deep."""

from noworse import nesting
from noworse.finding import Finding

ITSELF = {"self", "cls", "this", "&self", "&mut", "mut"}


def find(source, limits):
    levels = nesting.levels(source) if source.functions else []
    return [Finding(rule, (source.path,), _plain(function.name), size, f"{source.path}:{function.start_line}",
                    f"{function.name}: {says}; the limit is {limits[limit]}")
            for function in source.functions
            for rule, limit, size, says in _measure(function, nesting.deepest(levels, _own_lines(function, source)))
            if size > limits[limit]]


def _own_lines(function, source):
    """Its lines without those of the functions inside it, which answer for themselves."""
    lines = set(range(function.start_line, function.end_line + 1))
    for other in source.functions:
        if other is not function and function.start_line < other.start_line and other.end_line <= function.end_line:
            lines.difference_update(range(other.start_line, other.end_line + 1))
    return lines


def _measure(function, nest):
    """(rule, its limit, the size, the size in words) for each thing a function is measured by."""
    lines, decisions = function.nloc, function.cyclomatic_complexity
    inputs = len([name for name in function.parameters if name not in ITSELF])
    opens = ", ".join(map(str, nest))
    return [
        ("long_function", "function_lines", lines, f"{lines} lines of code"),
        ("branchy_function", "decisions", decisions, f"{decisions} decisions"),
        ("wide_function", "inputs", inputs, f"{inputs} inputs"),
        ("deep_function", "depth", len(nest), f"{len(nest)} levels deep, opening on lines {opens}"),
    ]


def _plain(name):
    """The name without its privacy mark, so that a function made public stays the same function."""
    return name.removeprefix("_")
