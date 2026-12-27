"""What git knows: which files there are, what they said before, and which of them have changed or moved."""

import subprocess

USUAL_MAIN_BRANCHES = ("origin/HEAD", "origin/main", "origin/master", "main", "master")
FILE_MODES = ("100644", "100755")  # Not links, and not other repositories inside this one.


class GitProblem(Exception):
    pass


class Git:
    def __init__(self, folder):
        self.root = folder
        self.root = self.ask("rev-parse", "--show-toplevel").strip()

    def ask(self, *words, given=""):
        try:
            done = subprocess.run(["git", *words], cwd=self.root, input=given.encode("utf-8"), capture_output=True)
        except FileNotFoundError:
            raise GitProblem("git was not found") from None
        if done.returncode:
            raise GitProblem(f"git {words[0]}: {done.stderr.decode('utf-8', 'replace').strip()}")
        return done.stdout.decode("utf-8", "replace")

    def knows(self, name):
        try:
            return bool(self.ask("rev-parse", "--verify", "--quiet", name + "^{commit}"))
        except GitProblem:
            return False

    def is_merging(self):
        return self.knows("MERGE_HEAD")

    def last_commit(self):
        """The last commit, or the empty tree while there is none."""
        return "HEAD" if self.knows("HEAD") else self.ask("hash-object", "-w", "-t", "tree", "--stdin").strip()

    def start_of_work(self, main_branch):
        """Where the work left the main branch. On the main branch itself that is what was pushed last."""
        if main_branch and not self.knows(main_branch):
            raise GitProblem(f"there is no branch called {main_branch}")
        main = main_branch or next((name for name in USUAL_MAIN_BRANCHES if self.knows(name)), "")
        if not main or not self.knows("HEAD"):
            return self.last_commit()
        return self.ask("merge-base", "HEAD", main).strip()

    def paths(self):
        """What is in the folder now, and not ignored."""
        return sorted(set(self._list("ls-files", "-z", "--cached", "--others", "--exclude-standard")))

    def paths_at(self, commit):
        rows = (row.split("\t", 1) for row in self._list("ls-tree", "-r", "-z", commit))
        return [path for about, path in rows if about.startswith(FILE_MODES)]

    def staged(self):
        """A tree of what is staged."""
        return self.ask("write-tree").strip()

    def texts_at(self, commit, paths):
        """{path: what it said in that commit}, all read in one go."""
        asked = "".join(f"{commit}:{path}\n" for path in paths)
        done = subprocess.run(["git", "cat-file", "--batch"], cwd=self.root, input=asked.encode("utf-8"),
                              capture_output=True, check=True)
        texts, at = {}, 0
        for path in paths:
            start = done.stdout.index(b"\n", at) + 1
            end = start + int(done.stdout[at:start].split()[-1])
            texts[path] = done.stdout[start:end]
            at = end + 1
        return texts

    def changed(self, before, after=None):
        """The files that are new or say something else than before. Without an after, what is in the folder counts."""
        rows = self._changes("diff", "--no-renames", before, *([after] if after else []))
        new = [] if after else self._list("ls-files", "-z", "--others", "--exclude-standard")
        return {name for status, _, name in rows if status != "D"} | set(new)

    def moved(self, before, after=None):
        """{old name: new name} of the files that have moved, even if they were changed as well in another commit."""
        steps = [("diff", before, after)] if after else [("diff", "HEAD")]
        if not after and self.knows("HEAD") and self.knows(before):
            steps.insert(0, ("log", "--format=", "--topo-order", "--reverse", f"{before}..HEAD"))
        came_from = {}
        for step in steps if self.knows("HEAD") else []:
            for _, old, new in self._changes(*step, "-M", "--diff-filter=R"):
                came_from[new] = came_from.pop(old, old)
        return {old: new for new, old in came_from.items()}

    def _list(self, *words):
        return self.ask(*words).split("\0")[:-1]

    def _changes(self, *words):
        """(what happened, old name, new name) for each file."""
        fields = iter(self._list(*words, "--name-status", "-z"))
        for status in fields:
            old = next(fields)
            yield status[0], old, next(fields) if status[0] == "R" else old
