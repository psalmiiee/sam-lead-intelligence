"""A stand-in for `node -c` on a machine without Node.js.

Node.js is not installed on the user's computer, so the project's JS syntax
checks and the two Node test files cannot be run there. This reads a
JavaScript file the way the browser will (comments, '...' / "..." strings,
`...` templates with ${ } nesting, regex literals) and reports the mistakes a
hand edit usually makes: a bracket that never closes, an unterminated string,
comment or template, or a bracket closed in the wrong order.

It is NOT a parser and cannot prove a file is valid JavaScript — only that
these specific breakages are absent.

Usage:
    python tests/js_smoke_check.py frontend/js/lead-detail.js [more files...]
"""

import sys

IDENT = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_$")
PAIRS = {")": "(", "]": "[", "}": "{"}
# A "/" can only start a regex where a value may start.
REGEX_PREV = set(
    ["", "(", ",", "=", ":", "[", "!", "&", "|", "?", "{", "}", ";",
     "+", "-", "*", "%", "<", ">", "return", "typeof", "in", "of", "case"]
)


def scan(path):
    src = open(path, encoding="utf-8").read()
    stack = []
    problems = []
    line = 1
    i = 0
    n = len(src)
    prev = ""

    def cite(msg, ln):
        problems.append("%s:%d: %s" % (path, ln, msg))

    while i < n:
        ch = src[i]

        if ch == "\n":
            line += 1
            i += 1
            continue

        # // comment
        if ch == "/" and i + 1 < n and src[i + 1] == "/":
            while i < n and src[i] != "\n":
                i += 1
            continue

        # /* comment */
        if ch == "/" and i + 1 < n and src[i + 1] == "*":
            close = src.find("*/", i + 2)
            if close == -1:
                cite("unterminated /* comment", line)
                return problems
            line += src.count("\n", i, close)
            i = close + 2
            continue

        # '...' or "..."
        if ch == "'" or ch == '"':
            quote = ch
            start = line
            i += 1
            while i < n and src[i] != quote:
                if src[i] == "\\":
                    i += 2
                    continue
                if src[i] == "\n":
                    cite("newline inside a string", start)
                    return problems
                i += 1
            if i >= n:
                cite("unterminated string", start)
                return problems
            i += 1
            prev = "str"
            continue

        # regex literal
        if ch == "/" and prev in REGEX_PREV:
            start = line
            i += 1
            in_class = False
            while i < n:
                c = src[i]
                if c == "\\":
                    i += 2
                    continue
                if c == "\n":
                    cite("newline inside a regex literal", start)
                    return problems
                if c == "[":
                    in_class = True
                elif c == "]":
                    in_class = False
                elif c == "/" and not in_class:
                    break
                i += 1
            if i >= n:
                cite("unterminated regex literal", start)
                return problems
            i += 1
            while i < n and src[i] in "gimsuyvd":
                i += 1
            prev = "regex"
            continue

        # `...` template, with ${ ... } allowed to nest
        if ch == "`":
            start = line
            i += 1
            depth = 0
            while i < n:
                c = src[i]
                if c == "\n":
                    line += 1
                if c == "\\":
                    i += 2
                    continue
                if c == "$" and i + 1 < n and src[i + 1] == "{":
                    depth += 1
                    i += 2
                    continue
                if c == "}" and depth > 0:
                    depth -= 1
                    i += 1
                    continue
                if c == "`" and depth == 0:
                    break
                i += 1
            if i >= n:
                cite("unterminated template literal", start)
                return problems
            i += 1
            prev = "str"
            continue

        if ch in "([{":
            stack.append((ch, line))
            prev = ch
            i += 1
            continue

        if ch in ")]}":
            if not stack:
                cite("closing %s with nothing open" % ch, line)
                return problems
            opener, opened_at = stack.pop()
            if opener != PAIRS[ch]:
                cite("closing %s closes %s opened on line %d" % (ch, opener, opened_at), line)
                return problems
            prev = ch
            i += 1
            continue

        if ch in IDENT:
            start_word = i
            while i < n and src[i] in IDENT:
                i += 1
            prev = src[start_word:i] if src[start_word:i] in ("return", "typeof", "case", "in", "of") else "id"
            continue

        if ch not in " \t\r":
            prev = ch
        i += 1

    for opener, opened_at in stack:
        cite("%s opened here is never closed" % opener, opened_at)
    return problems


def main(paths):
    if not paths:
        print("Give me one or more .js files to check.")
        return 2
    failed = False
    for path in paths:
        problems = scan(path)
        if problems:
            failed = True
            for p in problems:
                print("FAIL " + p)
        else:
            print("OK   " + path)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
