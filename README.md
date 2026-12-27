# noworse

A linter that only complains about what a change made worse.

Most linters greet an old project with ten thousand complaints, and then nobody reads them. noworse compares your work
with the commit it started from. What was already long, tangled or doubled stays silent. What you add or make worse is
reported, with how big it was before and a hint for how to fix it. So the code can only get better, at whatever pace
suits you.

```
$ noworse
long_function: name its steps as functions; what is decided stays at the top
  src/orders.py:42  place_order: 71 lines of code; the limit is 60  (was 64)
packed_line: one step per line: give the parts names, or lines of their own
  src/prices.py:18  does 13 things; the limit is 10: total = sum(round(p.net * (1 + p.tax), 2) for p in parts...  (new)
```

It works in any git repository, needs no settings to start with, and has one dependency,
[lizard](https://github.com/terryyin/lizard), which reads the code of some thirty languages.

## Start

You need Python 3.11 or newer, and git.

```
pip install git+https://github.com/benedictcarter/no_worse_code_linter
```

| Command | Tells you |
|---|---|
| `noworse` | what got worse since your work left the main branch, committed or not |
| `noworse --since COMMIT` | the same since any other commit |
| `noworse --staged` | what is worse in what you are about to commit |
| `noworse --scan [PATH]` | everything there is to find, new or old: a list for a quiet afternoon |

It exits with 1 if something got worse, and with 2 if it could not do its work. `--scan` always exits with 0. Of each
kind the worst ten are shown, and `--all` shows the rest.

To have every commit checked, put this into `.git/hooks/pre-commit` and make it executable:

```sh
#!/bin/sh
exec noworse --staged
```

A merge is let through, because it brings the work of others.

## What it looks for

| Rule | Reported when | Setting, and what it starts as |
|---|---|---|
| `long_function` | a function has more lines of code | `function_lines = 60` |
| `branchy_function` | it decides more often | `decisions = 15` |
| `wide_function` | it takes more inputs; `self` is none | `inputs = 6` |
| `deep_function` | branches and loops sit deeper inside each other | `depth = 3` |
| `packed_line` | one line does more: calls, assignments, calculations, branches | `line_steps = 10` |
| `wide_line` | a line has more characters, unless there is a link in it | `line_width = 120` |
| `private_touch` | code uses `other._name`, or C++ lets somebody in with `friend` | |
| `copy` | the same code is in two places, even with other names in it | `copy_tokens = 70` |
| `reach` | a file uses something that a module does not offer | see below |

Being exactly on a limit is fine.

`packed_line` is there because the other rules can be cheated: squeeze ten lines into one, and the function is short
again. It counts what a line does, not how long it is. A long list of values does nothing, so it is not packed.

## Settings

Everything is optional and goes into a file called `noworse.toml` in the top folder of the project:

```toml
main_branch = "trunk"               # If it is not called main or master.
off = ["wide_line"]                 # Rules you do not want.

[limits]
function_lines = 40
line_steps = 8

[files]
skip = ["generated/**"]             # As in .gitignore. Never looked at: node_modules, vendor, third_party, *.min.js.
read_as = { ".shader" = "cpp" }     # Files with other endings, and the ending they should be read as.

[[module]]                          # A folder with an inside and an outside.
folder = "engine"
offers = ["api.h", "public/**"]     # All others may use this. The rest is its own business.

[[accept]]                          # One finding you have looked at and want to keep.
rule = "long_function"
at = ["src/parse.py", "parse"]      # The file and the function, or only the file.
why = "a flat table reads better in one piece"
```

A name it does not know is an error, so a typo never just does nothing. Every `accept` needs its `why`.

## Languages

| | |
|---|---|
| Functions, lines and copies | everything lizard reads: C, C++, C#, Dart, GDScript, Go, Java, JavaScript, Kotlin, Lua, Objective-C, PHP, Python, R, Ruby, Rust, Scala, Solidity, Swift, TypeScript, Zig and more. Shaders are read as C++ |
| How deep functions nest | C, C++, C#, Dart, GDScript, Go, Java, JavaScript, Kotlin, Objective-C, PHP, Python, R, Rust, Solidity, Swift, TypeScript, shaders |
| Private names | Python, GDScript, JavaScript, TypeScript, and `friend` in C++ |
| Modules | C, C++, GDScript, JavaScript and TypeScript (relative imports), Python |

`--scan` says so when nesting is not measured in a language it found.

## What it cannot do

- It reads tokens, it does not compile. Of `#if ... #else ... #endif` only the first branch counts for nesting.
- Nesting was compared with real parsers on more than a thousand files of C++, GDScript and Python, and with the
  indentation of many files of JavaScript. For the other languages there are only the examples in `tests/`.
- A function that moves to another file counts as new there. A file that moves keeps its history.
- In a big project, copies are searched for in the widest folder around each changed file that has no more than 300
  files of code.
- It cannot tell whether a name is good, or whether the code is right.

## Working on it

```
python -m unittest
python -m noworse --scan
```

## Licence

[MIT](LICENSE)
