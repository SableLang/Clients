#!/usr/bin/env python3
"""Prints the packages a change can reach, as options for 'sable test'.

    python3 -I tools/members.py origin/master
    -p sable-postgres -p sable-redis

Run from the repository root. A package is reached when a file under its
directory changed since the merge base of HEAD and the given commit (commits,
edits and new files), or when a package it depends on by path is reached.
workspace.sb and sable-toolchain reach every package. Prints an empty line
when none is reached.

'sable test --affected' alone is not enough here: it takes a change to any
package.sb for a change to every test of the workspace, so a new dependency
or version of one client would run the server tests of all the others (#4).
"""

import pathlib
import re
import subprocess
import sys

EVERY_PACKAGE = {"workspace.sb", "sable-toolchain"}
PATH_DEPENDENCY = re.compile(r'\.path\(\s*"[^"]*"\s*,\s*"([^"]+)"')


def git(*arguments):
    return subprocess.run(
        ["git", *arguments], check=True, stdout=subprocess.PIPE, encoding="utf-8"
    ).stdout


def main():
    if len(sys.argv) != 2:
        print("usage: members.py <base>", file=sys.stderr)
        return 2

    base = git("merge-base", "HEAD", sys.argv[1]).strip()
    # Without renames, so that a file moved between packages changes both.
    changed = git("diff", "--name-only", "--no-renames", "-z", base).split("\0")
    changed += git("ls-files", "--others", "--exclude-standard", "-z").split("\0")

    root = pathlib.Path(".").resolve()
    dependencies = {}
    for manifest in sorted(root.glob("packages/*/package.sb")):
        paths = PATH_DEPENDENCY.findall(manifest.read_text(encoding="utf-8"))
        dependencies[manifest.parent.name] = {(manifest.parent / path).resolve().name for path in paths}

    if EVERY_PACKAGE.intersection(changed):
        reached = set(dependencies)
    else:
        parts = (path.split("/") for path in changed)
        reached = {part[1] for part in parts if part[0] == "packages" and len(part) > 2}
        while True:
            more = {name for name, needs in dependencies.items() if needs & reached} - reached
            if not more:
                break
            reached |= more

    # A package that was removed has nothing left to test.
    print(" ".join(f"-p {name}" for name in sorted(reached & set(dependencies))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
