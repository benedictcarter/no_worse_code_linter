"""How deep branches and loops sit inside each other, in languages whose blocks are braces or indentation.

A level is a branch or a loop. An `else if` goes on with its `if` and adds none. Neither do a `case`, a ternary, an
`&&`, a `try` or a function inside a function. It is worked out from the tokens alone, so code that is only half there
gives a count that may be too low, never an error.
"""

from collections import Counter
from typing import NamedTuple

PAIRS = {"(": ")", "[": "]", "{": "}", "${": "}"}
CLOSERS = set(PAIRS.values())
C_LEVELS = frozenset({"if", "for", "while", "do", "switch"})
ELSE = {"else", "elseif"}
MEMBER = {".", "::", "?.", "function", "func", "fn", "fun", "def"}
HEADER_WORDS = {"constexpr", "consteval", "await", "each", "!"}
NO_HEADER = {"do", "repeat", "loop"}
GOES_ON_AFTER_BLOCK = {";", ",", ".", "?.", "(", ")", "catch", "finally", "else"}
STILL_HEADER = {"{", "=", "|", "&&", "||"}
UNFINISHED = tuple(".?:+-*/%&|=<>,([{")
INDENTED = {"python", "gdscript"}
INDENTED_LEVELS = {"if", "for", "while", "match"}
INDENTED_ELSE = {"elif", "else"}
NEVER_IN_BRACKETS = {"def", "class", "return", "while", "with", "try", "except", "finally", "raise", "elif", "pass"}


class Braces(NamedTuple):
    levels: frozenset = C_LEVELS
    bare: bool = False        # Its headers stand without brackets: `if a {`.
    line_ends: bool = False   # The end of a line can end a statement.


SCRIPT = Braces(line_ends=True)
BRACES = {
    "cpp": Braces(), "objectivec": Braces(), "java": Braces(), "dart": Braces(), "solidity": Braces(),
    "csharp": Braces(C_LEVELS | {"foreach"}), "php": Braces(C_LEVELS | {"foreach"}),
    "javascript": SCRIPT, "typescript": SCRIPT, "tsx": SCRIPT,
    "kotlin": Braces(frozenset({"if", "for", "while", "do", "when"}), line_ends=True),
    "r": Braces(frozenset({"if", "for", "while", "repeat"}), line_ends=True),
    "swift": Braces(frozenset({"if", "for", "while", "repeat", "switch"}), bare=True),
    "go": Braces(frozenset({"if", "for", "switch", "select"}), bare=True),
    "rust": Braces(frozenset({"if", "for", "while", "loop", "match"}), bare=True),
}


def is_measured(language):
    return language in BRACES or language in INDENTED


def levels(source):
    """For each branch and loop the lines that those around it start on, outermost first, its own last."""
    if source.language in INDENTED:
        return list(indented_levels(source))
    if source.language in BRACES:
        return Walk(without_other_branches(source.tokens), source.language).all()
    return []


def deepest(found, lines):
    """The lines that the deepest nest within some lines opens on."""
    nests = ([line for line in nest if line in lines] for nest in found)
    return max(nests, key=len, default=[])


def without_other_branches(tokens):
    """Of `#if ... #else ... #endif` only the first branch, for both together often have a bracket too many."""
    kept, skipping = [], []
    for token in tokens:
        if not token.text.startswith("#"):
            if not any(skipping):
                kept.append(token)
            continue
        word = token.text[1:].split(maxsplit=2) or [""]
        if word[0].startswith("if"):
            skipping.append(word == ["if", "0"])
        elif word[0] in ("else", "elif") and skipping:
            skipping[-1] = not skipping[-1]
        elif word[0] == "endif" and skipping:
            skipping.pop()
    return kept


def indented_levels(source):
    """Blocks by indentation: each level lasts until a line that starts no further right than it does."""
    open_levels = []
    for statement in statements(source):
        first = statement[0]
        text = source.lines[first.line - 1].expandtabs(8)
        column = len(text) - len(text.lstrip())
        while open_levels and open_levels[-1][0] >= column + (first.text in INDENTED_ELSE):
            open_levels.pop()
        if opens_level(statement):
            open_levels.append((column, first.line))
            yield tuple(line for _, line in open_levels)


def opens_level(statement):
    """`match` can be a name as well, so it only counts where a block follows."""
    first, last = statement[0].text, statement[-1].text
    return first in INDENTED_LEVELS and (first != "match" or (last == ":" and len(statement) > 2))


def statements(source):
    """Its tokens, one list for each statement that starts a line."""
    depth, found = 0, []
    for token in source.tokens:
        before = found[-1][-1] if found else None
        starts_line = before is None or (token.line > before.last_line and before.text != "\\")
        if starts_line and token.text in NEVER_IN_BRACKETS:
            depth = 0  # A bracket was lost further up, in a text the tokens were read wrongly from.
        if starts_line and (depth == 0 or is_inner_statement(source, token)):
            found.append([])
        found[-1].append(token)
        depth = max(0, depth + (token.text in PAIRS) - (token.text in CLOSERS))
    return found


def is_inner_statement(source, token):
    """Between brackets a line can only start a statement in GDScript, whose functions may be arguments."""
    line = source.lines[token.line - 1].rstrip()
    return source.language == "gdscript" and token.text in INDENTED_LEVELS and (":" in line or line.endswith("\\"))


class Walk:
    """Goes through the tokens of a language with braces once and notes every level."""

    def __init__(self, tokens, language):
        self.tokens = tokens
        self.language = language
        self.grammar = BRACES[language]
        self.at = 0
        self.closers_ahead = Counter()
        self.found = []
        self.partner = partners(tokens)

    def all(self):
        while self.at < len(self.tokens):
            self.step(())
        return self.found

    def text(self, ahead=0):
        at = self.at + ahead
        return self.tokens[at].text if 0 <= at < len(self.tokens) else ""

    def step(self, inside):
        if self.text() in PAIRS:
            self.group(inside)
        elif self.starts_level():
            self.level(inside)
        else:
            self.at += 1

    def group(self, inside):
        """Everything up to the closing bracket. One that closes something further out is left for that."""
        closer = PAIRS[self.text()]
        self.closers_ahead[closer] += 1
        self.at += 1
        while self.at < len(self.tokens) and not self.closes_something():
            self.step(inside)
        self.closers_ahead[closer] -= 1
        self.at += self.text() == closer

    def closes_something(self):
        return self.text() in CLOSERS and self.closers_ahead[self.text()] > 0

    def starts_level(self):
        word, before, after = self.text(), self.text(-1), self.text(1)
        if word not in self.grammar.levels or before in MEMBER or after == ":" or self.is_label(word, before):
            return False
        if self.grammar.bare:
            return True
        if word in NO_HEADER:
            return after not in ("(", ")", ",", "=")
        return after == "(" or after in HEADER_WORDS or (word == "when" and after == "{")

    def is_label(self, word, before):
        """Swift names arguments `for`, PHP lets methods be called `->for()`, and in Rust `impl A for B` is no loop."""
        if self.language == "php":
            return before == "->"
        if self.language == "swift":
            return before in ("(", ",", "[")
        return self.language == "rust" and word == "for" and (before == ">" or before[-1:].isalnum())

    def level(self, inside):
        inside += (self.tokens[self.at].line,)
        self.found.append(inside)
        word = self.text()
        self.at += 1
        if word not in NO_HEADER:
            self.header(inside)
        self.body(inside)
        while word == "if" and self.text() in ELSE:
            self.at += 1
            if self.text() == "if":
                self.at += 1
            self.header(inside)
            self.body(inside)
        may_end_with_while = word == "do" or (word == "repeat" and not self.is_new_line())
        if may_end_with_while and self.text() == "while":
            self.at += 1

    def header(self, inside):
        if self.grammar.bare:
            while self.at < len(self.tokens) and not self.opens_body() and not self.closes_something():
                self.step(inside)
            return
        while self.text() in HEADER_WORDS:
            self.at += 1
        if self.text() == "(":
            self.group(inside)

    def opens_body(self):
        """Not every brace after a bare header does: `for x in []int{1, 2} {`, `if let Point { x } = p {`."""
        if self.text() != "{" or self.at not in self.partner:
            return self.text() == "{"
        end = self.partner[self.at]
        follows = self.tokens[end + 1] if end + 1 < len(self.tokens) else None
        return not (follows and follows.text in STILL_HEADER and follows.line == self.tokens[end].line)

    def body(self, inside):
        while self.text() == "[" and self.text(1) == "[":
            self.group(inside)
        if self.text() == "{":
            self.group(inside)
        else:
            self.statement(inside)

    def statement(self, inside):
        """A body without braces: up to the end of the statement, or of the one branch or loop it is."""
        start = self.at
        while self.at < len(self.tokens) and not self.closes_something():
            if self.text() in (";", ","):
                self.at += 1
                return
            if self.text() in ELSE or (self.at > start and self.ends_with_line()):
                return
            if self.starts_level():
                self.level(inside)
                return
            was_block = self.text() == "{"
            self.step(inside)
            if was_block and self.text() not in GOES_ON_AFTER_BLOCK:
                return

    def is_new_line(self):
        return 0 < self.at < len(self.tokens) and self.tokens[self.at].line > self.tokens[self.at - 1].last_line

    def ends_with_line(self):
        if not self.grammar.line_ends or not self.is_new_line():
            return False
        return not self.text(-1).endswith(UNFINISHED) and not self.text().startswith(UNFINISHED[:-3])


def partners(tokens):
    """Where each opening bracket closes."""
    found, waiting = {}, []
    for i, token in enumerate(tokens):
        if token.text in PAIRS:
            waiting.append(i)
        elif token.text in CLOSERS and waiting and PAIRS[tokens[waiting[-1]].text] == token.text:
            found[waiting.pop()] = i
    return found
