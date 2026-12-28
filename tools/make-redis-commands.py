#!/usr/bin/env python3
"""Writes what follows from the commands of sable-redis as requests.

Each command is written once, as a method that gives a `RedisRequest`: in
`RedisRequests+<Family>.sb`, and in `SingleRequests+Blocking.sb` where it blocks.
From these this makes

- `RedisCommands+<Family>.sb`: the same methods, which run the request at once;
- `RedisRequests+Texts.sb`: for a method that says by `as:` what values are
  read as, the one without it, which reads texts.

    python3 -I tools/make-redis-commands.py            writes them
    python3 -I tools/make-redis-commands.py --check    fails if they are not so
"""

import re
import sys
from pathlib import Path

SOURCES = Path(__file__).resolve().parent.parent / "packages/sable-redis/src"
TEXTS = "RedisRequests+Texts.sb"
NOTE = "// Made by tools/make-redis-commands.py from {}: change that, and run it.\n"
METHOD = re.compile(
    r"(?P<doc>(?:    ///.*\n)+)    @discardable\n"
    r"    (?:public )?fn (?P<name>\w+)(?:<(?P<generics>[^(]*)>)?\((?P<parameters>.*)\) -> RedisRequest<(?P<result>.*)> \{\n"
    r"        return (?P<kind>request|reading)\("
)
AS = re.compile(r", as type: V\.Type$")


def split(parameters):
    """At the commas outside of brackets."""
    parts, depth, start = [], 0, 0
    for i, c in enumerate(parameters):
        depth += (c in "([<") - (c in ")]>")
        if c == "," and depth == 0:
            parts.append(parameters[start:i].strip())
            start = i + 1
    return [p for p in parts + [parameters[start:].strip()] if p]


def passed(parameters):
    """The parameters handed on, each under its label."""
    given = []
    for parameter in split(parameters):
        names = parameter.split(":")[0].split()
        given.append(names[-1] if names[0] == "_" else f"{names[0]}: {names[-1]}")
    return ", ".join(given)


def as_texts(method):
    """The method reading texts, or none where it does not say what it reads."""
    if not AS.search(method["parameters"]):
        return None
    texts = dict(method)
    texts["parameters"] = AS.sub("", method["parameters"])
    texts["generics"] = ", ".join(g for g in split(method["generics"]) if not g.startswith("V:"))
    texts["result"] = re.sub(r"\bV\b", "String", method["result"])
    return texts


def signature(method):
    generics = f"<{method['generics']}>" if method["generics"] else ""
    return f"{method['name']}{generics}({method['parameters']})"


def direct(method, also=""):
    """The method that runs the request."""
    changes = method["kind"] == "request" and method["result"] != "()"
    result = "" if method["result"] == "()" else f" -> {method['result']}"
    call = f"try await run(SingleRequests().{method['name']}({passed(method['parameters'])}{also}))"
    body = f" {{\n        {call}\n    }}" if not result else f" => {call}"
    return f"{method['doc']}{'    @discardable' + chr(10) if changes else ''}    public async fn {signature(method)} throws{result}{body}"


def text_request(method, texts):
    given = passed(texts["parameters"])
    return (
        f"{texts['doc']}    @discardable\n    public fn {signature(texts)} -> RedisRequest<{texts['result']}>"
        f" => {method['name']}({given}, as: String.self)"
    )


def file(source, imports, extended, methods):
    lead = "".join(f"import {i}\n" for i in sorted(imports))
    return f"module Redis\n\n{lead}{chr(10) if lead else ''}{NOTE.format(source)}extension {extended} {{\n" + "\n\n".join(methods) + "\n}\n"


def made():
    files, texts, all_imports = {}, [], set()
    sources = sorted(p for p in SOURCES.glob("RedisRequests+*.sb") if p.name != TEXTS)
    for path in [*sources, SOURCES / "SingleRequests+Blocking.sb"]:
        source = path.read_text(encoding="utf-8")
        methods = [m.groupdict() for m in METHOD.finditer(source)]
        if len(methods) != source.count("@discardable"):
            sys.exit(f"{path.name}: {source.count('@discardable')} requests, of which {len(methods)} are read")
        imports = set(re.findall(r"^import (\S+)$", source, re.M))
        written = []
        for method in methods:
            written.append(direct(method))
            if short := as_texts(method):
                # No batch has those that block, nor their short form.
                written.append(direct(short, "" if path in sources else ", as: String.self"))
                if path in sources:
                    texts.append(text_request(method, short))
                    all_imports |= {"Sable.Time"} if "Duration" in short["parameters"] else set()
        files[f"RedisCommands+{path.stem.split('+')[1]}.sb"] = file(path.name, imports, "RedisCommands", written)
    files[TEXTS] = file("the other files of RedisRequests", all_imports, "RedisRequests", texts)
    return files


def main():
    wrong = []
    for name, text in made().items():
        path = SOURCES / name
        if sys.argv[1:] == ["--check"]:
            if not path.exists() or path.read_text(encoding="utf-8") != text:
                wrong.append(name)
        else:
            path.write_text(text, encoding="utf-8", newline="\n")
    if wrong:
        sys.exit(f"not as tools/make-redis-commands.py writes them: {', '.join(wrong)}")


main()
