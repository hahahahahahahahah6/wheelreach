"""Parse wheel filenames for regular CPython on Linux x86-64.

Wheel Python and ABI tags are evaluated as pairs. Linux x86-64, manylinux,
musllinux and platform-independent wheels are accepted by this model.
"""
from __future__ import annotations

import re

_CP_TAG = re.compile(r"^cp3(\d+)$")
_ABI3_PY = re.compile(r"^cp3(\d+)$")


def parse_wheel_filename(filename: str) -> dict | None:
    """Split a wheel filename into its tags. Returns None if not parseable."""
    if not filename.endswith(".whl"):
        return None
    stem = filename[:-4]
    parts = stem.split("-")
    if len(parts) < 5 or any(not part or any(not tag for tag in part.split(".")) for part in parts):
        return None
    pythontag, abitag, platformtag = parts[-3], parts[-2], parts[-1]
    return {
        "python_tags": pythontag.split("."),
        "abi_tags": abitag.split("."),
        "platform_tags": platformtag.split("."),
        "filename": filename,
    }


def _pair_matches(py: str, abi: str, major: int, minor: int) -> bool:
    want = f"cp{major}{minor}"
    if abi == want:
        return py == want
    match = re.fullmatch(r"cp(\d)(\d+)", py)
    if abi == "abi3":
        return bool(match and int(match.group(1)) == major and int(match.group(2)) <= minor)
    if abi != "none":
        return False
    if match:
        return py == want
    if py == f"py{major}":
        return True
    generic = re.fullmatch(r"py(\d)(\d+)", py)
    return bool(generic and int(generic.group(1)) == major and int(generic.group(2)) <= minor)


def _platform_tag_matches(platform_tags: list[str]) -> bool:
    for tag in platform_tags:
        if tag == "any":
            return True
        if tag == "linux_x86_64":
            return True
        if tag.endswith("x86_64") and (
            tag.startswith("manylinux") or tag.startswith("musllinux")
        ):
            return True
    return False


def wheel_supports(parsed: dict, major: int = 3, minor: int = 10) -> bool:
    """True if a parsed wheel filename installs on CPython major.minor / linux x86-64."""
    return (
        any(_pair_matches(py, abi, major, minor) for py in parsed["python_tags"] for abi in parsed["abi_tags"])
        and _platform_tag_matches(parsed["platform_tags"])
    )


def compatible_wheels(filenames: list[str], major: int, minor: int) -> list[str]:
    """Filenames of wheels compatible with CPython major.minor on linux x86-64."""
    out = []
    for name in filenames:
        parsed = parse_wheel_filename(name)
        if parsed and wheel_supports(parsed, major, minor):
            out.append(name)
    return out
