#!/usr/bin/env python3
"""Writes the tables of SASLprep, packages/sable-wire/src/Sasl/SaslPrepTables.sb.

    python3 -I tools/make-saslprep-tables.py

Run from the repository root. The tables are RFC 3454's, of Unicode 3.2, which
Python's stringprep module has; they never change, so this is run again only
to change their form.
"""

import pathlib
import stringprep

OUTPUT = pathlib.Path("packages/sable-wire/src/Sasl/SaslPrepTables.sb")


def refused(c):
    """RFC 4013 §2.3's prohibited output, and §2.5's unassigned code points."""
    return (
        stringprep.in_table_a1(c)
        or stringprep.in_table_c12(c)
        or stringprep.in_table_c21_c22(c)
        or stringprep.in_table_c3(c)
        or stringprep.in_table_c4(c)
        or stringprep.in_table_c5(c)
        or stringprep.in_table_c6(c)
        or stringprep.in_table_c7(c)
        or stringprep.in_table_c8(c)
        or stringprep.in_table_c9(c)
    )


TABLES = [
    ("spaces", "Spaces other than ASCII's (C.1.2), mapped to a space.", stringprep.in_table_c12),
    ("nothing", "What is commonly mapped to nothing (B.1).", stringprep.in_table_b1),
    ("refused", "What the result may not have: C.1.2 to C.9, and the code points\n    /// unassigned in Unicode 3.2 (A.1).", refused),
    ("rightToLeft", "Characters written from right to left (D.1).", stringprep.in_table_d1),
    ("leftToRight", "Characters written from left to right (D.2).", stringprep.in_table_d2),
]


def ranges(test):
    found = []
    for code in range(0x110000):
        if test(chr(code)):
            if found and found[-1][1] == code - 1:
                found[-1][1] = code
            else:
                found.append([code, code])
    return found


def main():
    lines = [
        "module Wire.Sasl",
        "",
        "// Written by tools/make-saslprep-tables.py from RFC 3454's tables: change",
        "// that, not this.",
        "",
        "/// The characters SASLprep treats alike, each table the first and last code",
        "/// point of every range, in order.",
        "struct SaslPrepTables {",
    ]
    for index, (name, comment, test) in enumerate(TABLES):
        if index:
            lines.append("")
        lines.append(f"    /// {comment}")
        lines.append(f"    static const {name}: U32[] = [")
        numbers = [f"0x{n:04X}" for pair in ranges(test) for n in pair]
        for at in range(0, len(numbers), 12):
            lines.append("        " + ", ".join(numbers[at:at + 12]) + ",")
        lines.append("    ]")
    lines.append("}")
    OUTPUT.write_text("\n".join(lines) + "\n", encoding="utf-8")


main()
