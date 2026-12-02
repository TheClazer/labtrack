"""Split a .sql file into statements the way the mysql client does,
honouring DELIMITER lines, quotes and comments, so files written for
MySQL Workbench / the CLI can also be executed from Python."""
from __future__ import annotations

from pathlib import Path


def split_sql(text: str) -> list[str]:
    statements: list[str] = []
    delimiter = ";"
    buf: list[str] = []
    for raw_line in text.splitlines():
        stripped = raw_line.strip()
        if stripped.upper().startswith("DELIMITER ") and not _has_code("".join(buf)):
            delimiter = stripped.split(None, 1)[1].strip()
            continue
        buf.append(raw_line + "\n")
        joined = "".join(buf)
        end = _find_delimiter(joined, delimiter)
        while end is not None:
            stmt = joined[:end].strip()
            if _has_code(stmt):
                statements.append(stmt)
            joined = joined[end + len(delimiter):]
            end = _find_delimiter(joined, delimiter)
        buf = [joined] if joined.strip() else []
    tail = "".join(buf).strip()
    if _has_code(tail):
        statements.append(tail)
    return statements


def _find_delimiter(s: str, delim: str) -> int | None:
    i, n, quote = 0, len(s), None
    while i < n:
        ch = s[i]
        if quote:
            if ch == "\\" and quote != "`":
                i += 2
                continue
            if ch == quote:
                quote = None
        elif ch in ("'", '"', "`"):
            quote = ch
        elif s.startswith("--", i) and (i + 2 >= n or s[i + 2] in " \t\n"):
            nl = s.find("\n", i)
            if nl == -1:
                return None
            i = nl
        elif ch == "#":
            nl = s.find("\n", i)
            if nl == -1:
                return None
            i = nl
        elif s.startswith("/*", i):
            close = s.find("*/", i + 2)
            if close == -1:
                return None
            i = close + 1
        elif s.startswith(delim, i):
            return i
        i += 1
    return None


def _has_code(stmt: str) -> bool:
    for line in stmt.splitlines():
        t = line.strip()
        if t and not t.startswith("--") and not t.startswith("#"):
            return True
    return False


def load(path: Path) -> list[str]:
    return split_sql(path.read_text(encoding="utf-8"))
