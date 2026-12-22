# Working on Clients: notes for coding agents

Clients for databases, caches, message brokers and Kubernetes, a query layer
and real-time hubs, written in Sable. [README.md](README.md) has the packages
and their state; [CONTRIBUTING.md](CONTRIBUTING.md) has the layout and the
commands; this file is what to hold to while changing things. The plan is
[#1](https://github.com/SableLang/Clients/issues/1).

## Ground rules

- **Pure Sable on the standard library.** No client wraps a C one. SQLite is
  the exception, as it is a C library.
- **One package per client,** each with its own version. A client depends on
  the toolchain and on the package of shared code (#6, #7), and never on
  another client. What builds on a client (the Redis cache, #46) is a package
  of its own.
- **Modules do not use the `Sable.` prefix,** which is the standard library's.
  The package is `sable-redis`, the module `Redis`.
- **Encoding and decoding are separate from the network:** functions over
  bytes, tested everywhere without a server.
- **A server is not trusted.** Lengths, counts and nesting it sends have
  limits, and passwords and tokens never appear in errors or logs.
- **A gap in Sable is fixed in Sable.** Where the fix is too big for the
  change at hand, a workaround may stay only with an issue here that shows
  the gap, links the Sable issue, and names every place the workaround is
  used (file, line, what to undo), so it can be taken out when the gap
  closes. Label it `blocked: sable`.
- **Breaking changes are fine:** there are no users. No deprecation shims.
- **One spelling for each thing.** Before adding API, look for what exists
  (here, in the other clients, and in Sable's library, `Sable.Data` first);
  extend it rather than add a rival.
- **One public type per file, named after it.** A private type that exists
  only to serve the public one in the same file may stay with it; the moment
  it is used elsewhere it gets its own file.
  `python3 -I tools/check-type-files.py`, run by CI, fails when one is named
  from another file.
- **Each module has an index file,** `src/lib.sb` for a package's root module
  and `src/<Module>/<Module>.sb` for another, holding the module's own
  comment — what belongs in it, what it was ported from, what it is waiting
  on — and declaring nothing at all.
- **Every module is listed in its package's `package.sb`** with its tier,
  `.core` or `.extension`. A core module never imports an extension one
  (S3239).
- **Ported code keeps its copyright notice:** CONTRIBUTING.md, "Ported code",
  says how. Check the license before porting, not after.

## Building and testing

```bash
sable fmt --check
sable check --deny-warnings
sable test --affected origin/master
sable test --doc --affected origin/master
```

- Run from the repository root: each command covers every package, and tests
  find their data from there. `-p <package>` names one.
- **Run only the tests your change reaches, never the whole suite.**
  `--affected origin/master` selects the test modules of the units your
  branch changed (commits, staged and unstaged edits, new files) and of every
  unit depending on them; `--list` says which and why. While developing, a
  filter (`sable test -p <package> <TestClass>`) is enough.
- A change to any `package.sb` makes `--affected` select every test of every
  package. Add `$(python3 -I tools/members.py origin/master)` to keep to the
  packages reached, as a pull request's CI does. A change to `workspace.sb`
  or `sable-toolchain` does reach every package.
- A changed file `--affected` lists as unmapped (a recorded exchange, a
  certificate) reaches no test: declare it in the manifest's `tests:`
  `TestSelection`. CI fails on one under a package's `tests/`.
- The toolchain is pinned in `sable-toolchain`, and CI's action by its tag in
  `.github/workflows/ci.yml`. Raising them is a change of its own, with the
  reason in the commit message.

## Tests

- `expect`, `require`, `expectThrows`, cases with `@test(arguments:)`,
  fixtures, `forAll`. One test file per type, named `<Type>Tests.sb`, its
  module `<Type>Tests`, in the folder of the package's `tests/` that mirrors
  the type's folder of `src/`.
- **No test reaches the Internet, sleeps to wait for an order, or depends on
  the clock.** A test that needs a real server starts it itself, on loopback.
- **What a runner may lack is a `skip(if:)` with the reason**, not a silent
  pass. How the servers are found, and which are required in CI, is being
  decided in [#3](https://github.com/SableLang/Clients/issues/3).
- Each type has tests, doc comments with ```sable examples, and each package
  has coverage of at least 85% of lines and 70% of branches.

## Language habits

- `_ = expr` discards a value; `let _ = expr` is a lint warning.
- An `if let`/`while let` binding ends with the statement or the loop turn.
- A computed property is `var x: T => expr`, or `var x: T { get { ... } }`.

## Commits and issues

- No `Co-Authored-By` lines in commit messages.
- `Fixes #N` only when every "Done when" item of the issue is truly met;
  otherwise `Part of #N`.
- A report or issue says what was not run or not verified, plainly.
