"""Version ordering and target parsing (stdlib only)."""
from __future__ import annotations
import re

_VERSION = re.compile(r'''^v?(?:(\d+)!)?(\d+(?:\.\d+)*)(?:[-_.]?(a|alpha|b|beta|rc|c|pre|preview)[-_.]?(\d*))?(?:(?:-(\d+))|(?:[-_.]?(post|rev|r)[-_.]?(\d*)))?(?:[-_.]?(dev)[-_.]?(\d*))?(?:\+([a-z0-9]+(?:[-_.][a-z0-9]+)*))?$''', re.I)


def _parsed(version: str):
    m = _VERSION.fullmatch(version.strip())
    if not m:
        return None
    epoch, release, pre, pre_num, post_dash, post, post_num, dev, dev_num, local = m.groups()
    rel = tuple(int(x) for x in release.split('.'))
    while len(rel) > 1 and rel[-1] == 0:
        rel = rel[:-1]
    if pre:
        phase = {'a': 0, 'alpha': 0, 'b': 1, 'beta': 1, 'c': 2, 'rc': 2, 'pre': 2, 'preview': 2}[pre.lower()]
        prekey = (phase, int(pre_num or 0))
    elif dev and not post and post_dash is None:
        prekey = (-1, 0)
    else:
        prekey = (3, 0)
    postkey = (1, int(post_dash or post_num or 0)) if post or post_dash is not None else (0, 0)
    devkey = (0, int(dev_num or 0)) if dev else (1, 0)
    localkey = tuple((1, int(x)) if x.isdigit() else (0, x.lower()) for x in re.split(r'[-_.]', local)) if local else ()
    return (int(epoch or 0), rel, prekey, postkey, devkey, (1, localkey) if local else (0, ()))


def version_key(version: str):
    parsed = _parsed(version)
    return (1, parsed, version) if parsed is not None else (0, (), version)


def sort_versions_newest_first(versions) -> list[str]:
    return sorted(set(versions), key=version_key, reverse=True)


def is_prerelease(version: str) -> bool:
    m = _VERSION.fullmatch(version.strip())
    return bool(m and (m.group(3) or m.group(8)))


def parse_python_set(text: str) -> list[tuple[int, int]]:
    out = []
    for piece in text.split(','):
        piece = piece.strip()
        if not piece:
            continue
        m = re.fullmatch(r'(\d+)\.(\d+)', piece)
        if not m:
            raise ValueError(f'bad python version {piece!r}, want MAJOR.MINOR')
        major, minor = map(int, m.groups())
        if major != 3 or minor > 99:
            raise ValueError(f'unsupported python version {piece!r}, expected 3.0 through 3.99')
        out.append((major, minor))
    if not out:
        raise ValueError('empty python set')
    return sorted(set(out))
