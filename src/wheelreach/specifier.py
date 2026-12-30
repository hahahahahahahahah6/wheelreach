"""Evaluate PEP 440-ish Requires-Python specifiers (stdlib only).

Supports the operators pip actually uses in Requires-Python:
==, !=, >=, <=, >, <, ~=, and comma-separated AND clauses, with optional
".*" wildcards (e.g. ==3.11.*). Only major.minor comparisons are made --
patch releases are irrelevant for reachability.
"""
from __future__ import annotations

import re

_OPS = ("==", "!=", ">=", "<=", "~=", ">", "<")
_CLAUSE = re.compile(r"^(==|!=|>=|<=|~=|>|<)\s*([0-9][0-9a-zA-Z.*]*)\s*$")


def _parse_version(text: str) -> tuple:
    """'3.11.*' -> (3, 11, '*'); '3.11' -> (3, 11)."""
    parts: list = []
    for piece in text.split("."):
        if piece == "*":
            parts.append("*")
        elif piece.isdigit():
            parts.append(int(piece))
        else:
            raise ValueError(f"bad version {text!r}")
    return tuple(parts)


def _cmp(a: tuple[int, int], b: tuple) -> int:
    """Compare (major, minor) against a parsed spec version (may have '*')."""
    b2 = tuple(0 if p == "*" else p for p in b[:2])
    while len(b2) < 2:
        b2 = b2 + (0,)
    return (a > b2) - (a < b2)


def _matches_one(python: tuple[int, int], op: str, ver: tuple) -> bool:
    if "*" in ver:
        prefix = tuple(p for p in ver if p != "*")
        plen = len(prefix)
        if op == "==":
            return python[:plen] == prefix
        if op == "!=":
            return python[:plen] != prefix
        raise ValueError(f"wildcard only supports == and !=, got {op}")
    c = _cmp(python, ver)
    if op == "==":
        return c == 0
    if op == "!=":
        return c != 0
    if op == ">=":
        return c >= 0
    if op == "<=":
        return c <= 0
    if op == ">":
        return c > 0
    if op == "<":
        return c < 0
    if op == "~=":
        # ~=3.11 means >=3.11, ==3.*
        if len(ver) < 2:
            raise ValueError(f"~= needs at least major.minor, got {ver}")
        return _cmp(python, ver) >= 0 and python[:min(len(ver) - 1, 2)] == ver[:2][:min(len(ver) - 1, 2)]
    raise ValueError(f"unknown operator {op!r}")


def _parse_spec(spec: str | None) -> list:
    if spec is None or (isinstance(spec, str) and not spec.strip()):
        return []
    if not isinstance(spec, str):
        raise ValueError("specifier must be a string")
    clauses = []
    for clause in spec.split(","):
        m = _CLAUSE.fullmatch(clause.strip())
        if not m:
            raise ValueError(f"unsupported Requires-Python clause {clause!r}")
        op, text = m.groups()
        ver = _parse_version(text)
        if "*" in ver and (ver[-1] != "*" or ver.count("*") != 1 or op not in ("==", "!=")):
            raise ValueError(f"invalid wildcard in {clause!r}")
        if op == "~=" and len(ver) < 2:
            raise ValueError("~= needs at least major.minor")
        clauses.append((op, ver))
    return clauses


def validate(spec: str | None) -> None:
    """Raise ValueError if a specifier is malformed."""
    _parse_spec(spec)


def allows(spec: str | None, major: int, minor: int) -> bool:
    """Evaluate all parsed clauses at major.minor granularity."""
    return all(_matches_one((major, minor), op, ver) for op, ver in _parse_spec(spec))
