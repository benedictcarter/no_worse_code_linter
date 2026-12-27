"""Lines that are too wide, and lines that do too much.

What a line does is counted: each call, each assignment, each calculation or comparison, and each branch or loop. Long
lists of values and long texts do nothing, so they never make a line packed. They can still make it too wide.
"""

from collections import Counter

from noworse.finding import Finding
from noworse.source import is_name

SHOWN = 60
BRANCHES = {"if", "elif", "elsif", "for", "foreach", "while", "switch", "match", "when", "catch", "except"}
NOT_CALLED = BRANCHES | {"and", "or", "not", "in", "is", "return", "def", "func", "function", "fn", "fun", "else"}
ASSIGNMENTS = {"=", ":=", "+=", "-=", "*=", "/=", "%=", "&=", "|=", "^=", "<<=", ">>=", "//=", "**=", "??=", "++", "--"}
CALCULATIONS = {"+", "-", "/", "%", "**", "//", "==", "!=", "===", "!==", "<=", ">=", "&&", "||", "?", "??", "|", "^",
                "and", "or"}
CALCULATIONS_IF_SPACED = {"<", ">", "*", "&"}
VALUE_ENDS = (")", "]", '"', "'", "`")
UNBREAKABLE = "://"


def find(source, limits):
    return _wide(source, limits["line_width"]) + _packed(source, limits["line_steps"])


def _wide(source, limit):
    return [_finding("wide_line", source, number, len(line), f"{len(line)} characters; the limit is {limit}")
            for number, line in enumerate(source.lines, 1)
            if len(line) > limit and UNBREAKABLE not in line]


def _packed(source, limit):
    return [_finding("packed_line", source, number, steps, f"does {steps} things; the limit is {limit}")
            for number, steps in sorted(steps_by_line(source.tokens).items()) if steps > limit]


def _finding(rule, source, number, size, says):
    text = source.lines[number - 1].strip()
    shown = text if len(text) <= SHOWN else text[:SHOWN] + "..."
    return Finding(rule, (source.path,), "", size, f"{source.path}:{number}", f"{says}: {shown}", text)


def steps_by_line(tokens):
    steps = Counter()
    for i, token in enumerate(tokens):
        steps[token.line] += _is_step(token, tokens[i - 1].text if i else "")
    return steps


def _is_step(token, before):
    if token.text == "(":
        return is_name(before) and before not in NOT_CALLED
    if token.text in CALCULATIONS or (token.spaced and token.text in CALCULATIONS_IF_SPACED):
        return before.endswith(VALUE_ENDS) or before[-1:].isalnum() or before[-1:] == "_"
    return token.text in BRANCHES or token.text in ASSIGNMENTS
