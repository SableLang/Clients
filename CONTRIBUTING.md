# Contributing to Clients

## The layout

| Where | What |
|---|---|
| `workspace.sb` | the workspace: every directory under `packages/` is a member |
| `sable-toolchain` | the toolchain version this repository is built with |
| `packages/<package>/package.sb` | a package's manifest: its version, its modules and their tiers |
| `packages/<package>/src/lib.sb` | the package's root module index: its comment, and no declarations |
| `packages/<package>/src/<Type>.sb` | one file per type of the root module, named after it |
| `packages/<package>/src/<Module>/<Module>.sb` | another module's index |
| `packages/<package>/src/<Module>/<Type>.sb` | one file per type of that module |
| `packages/<package>/generators/` | its source generators, and under `tests/` a case for each thing they write or refuse: read what `sable test --bless` writes before committing it |
| `packages/<package>/tests/<Type>Tests.sb` | one per type, its module `<Type>Tests`, in the folder mirroring the type's under `src/` |
| `packages/<package>/benches/<name>/<name>.sb` | a benchmark, run by `sable bench -p <package> --counters` |
| `packages/<package>/fuzz/<Module.function>/` | the inputs a `@fuzz` function begins with. In the package's directory `sable fuzz` runs it, with a clang that has libFuzzer (`CC=/opt/homebrew/opt/llvm/bin/clang` on macOS); CI does for a minute |
| `tools/make-saslprep-tables.py` | writes the tables of SASLprep in `sable-wire` |
| `tools/make-redis-commands.py` | writes the methods of `sable-redis` that run a command at once, from those that make a request of it |
| `tools/members.py` | the packages a change reaches, as options for `sable test` |
| `tools/check-type-files.py` | fails on a type used outside the file of another type it is declared in |
| `tools/check-coverage.py` | fails when a package's tests cover too little of it |

A package's directory has the package's name. A module's directory is the
part of its name after the package's root module, dots and all.

**One public type per file, named after it** — see [AGENTS.md](AGENTS.md).

## The commands

```bash
sable check --deny-warnings
```

```bash
sable test --affected origin/master
```

```bash
sable test --doc --affected origin/master
```

```bash
sable fmt
```

```bash
sable test --coverage -p <package>
```

`--affected origin/master` runs only the tests a change since master can
reach (`--list` says which and why).

It takes a change to any `package.sb` for a change to every test in the
workspace, though. So a pull request's CI first asks `tools/members.py` which
packages the change reaches, by their files and by the packages they depend
on, and tests only those. To run what it runs, after a change to a manifest:

```bash
sable test --affected origin/master $(python3 -I tools/members.py origin/master)
```

It prints nothing when the change reaches no package, and then there is
nothing to run. master's CI runs every test. The coverage job runs every test
of the packages reached.

## Tests with a real server

A test starts its server in a container with `TestServer`, of
`sable-client-testing`, a dev dependency of the packages that use it. It is
skipped, with the reason, where Docker does not run or the image is not on the
machine. To have the images pulled, and a server that is missing fail the
test, as CI does on Linux:

```bash
SABLE_TEST_SERVERS=required sable test --affected origin/master
```

No container is left when the test ends, whichever way it does.

## Adding a client

1. Make `packages/sable-<client>/` with a `package.sb` like the others'. The
   workspace finds it by its glob.
2. Give it a root module without the `Sable.` prefix, with an index file
   `src/lib.sb` holding the module's comment and no declarations.
3. Write a package it needs from here as `.path("<name>", "../<name>")`:
   `tools/members.py` reads that form.
4. Add a row to the table in [README.md](README.md).

Change the client's state in that table with the change that changes it.

## Ported code

This repository is under the [Apache License 2.0](LICENSE). Code ported or
generated from an existing project keeps that project's copyright notice:

1. Check first that its license allows it here, and say which one it is in
   the pull request.
2. Keep the notice at the top of each file ported, with the project's address
   and the commit it was read at.
3. Put the license's text in the package, as `LICENSES/<Project>.txt`, so that
   it is published with it. If the project has a `NOTICE` file, keep what it
   says about the ported parts beside it.

Reading a client to learn what a server expects, and writing our own, is not
porting. Copying its structure and tests is.

## Before opening a pull request

- `sable fmt --check` and `sable check --deny-warnings` pass, and so do the
  tests and doc examples the change reaches.
- Anything not run or not verified is said plainly in the description.
