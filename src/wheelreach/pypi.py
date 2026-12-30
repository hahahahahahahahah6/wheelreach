"""Fetch PyPI release metadata (stdlib only)."""
from __future__ import annotations
import json
from urllib.parse import quote
from .http import FetchError, fetch
from .versions import is_prerelease, sort_versions_newest_first


def fetch_pypi_info(name: str, get=fetch, timeout: float = 30) -> dict:
    """Fetch releases; get accepts a URL and optionally a timeout keyword."""
    url = f"https://pypi.org/pypi/{quote(name, safe='')}/json"
    try:
        try:
            body, _ = get(url, timeout=timeout)
        except TypeError:
            body, _ = get(url)
    except FetchError as exc:
        if 'HTTP 404' in str(exc):
            raise FetchError(f'package {name!r} not found on PyPI') from exc
        raise
    try:
        data = json.loads(body)
    except (ValueError, TypeError, UnicodeError) as exc:
        raise FetchError(f'GET {url}: invalid JSON: {exc}') from exc
    if not isinstance(data, dict) or not isinstance(data.get('info', {}), dict) or not isinstance(data.get('releases', {}), dict):
        raise FetchError(f'GET {url}: invalid PyPI metadata structure')
    out = {'versions': [], 'releases': {}}
    for version, files in data.get('releases', {}).items():
        if not isinstance(files, list) or not files:
            continue
        wheels, yanked_wheels, specs = [], [], []
        wheel_specs = {}
        has_sdist = yanked_sdist = False
        sdist_specs = []
        for entry in files:
            if not isinstance(entry, dict) or not isinstance(entry.get('filename'), str):
                continue
            fn = entry['filename']
            pt = entry.get('packagetype')
            if pt is None:
                pt = 'bdist_wheel' if fn.endswith('.whl') else 'sdist' if fn.endswith(('.tar.gz', '.zip', '.tgz', '.tar.bz2', '.tar.xz')) else None
            spec = entry.get('requires_python')
            if pt == 'bdist_wheel' and fn.endswith('.whl'):
                if entry.get('yanked'):
                    yanked_wheels.append(fn)
                else:
                    wheels.append(fn); wheel_specs[fn] = spec; specs.append(spec)
            elif pt == 'sdist':
                if entry.get('yanked'):
                    yanked_sdist = True
                else:
                    has_sdist = True; sdist_specs.append(spec); specs.append(spec)
        common = specs[0] if specs and all(x == specs[0] for x in specs) else None
        release = {'requires_python': common, 'wheels': wheels, 'wheel_requires_python': wheel_specs,
                   'has_sdist': has_sdist, 'yanked_wheels': yanked_wheels, 'yanked_sdist': yanked_sdist}
        if has_sdist:
            release['sdist_requires_python'] = sdist_specs[0] if all(x == sdist_specs[0] for x in sdist_specs) else None
        out['versions'].append(version); out['releases'][version] = release
    return out


def latest_version(versions: list[str]) -> str | None:
    ordered = sort_versions_newest_first(versions)
    return next((v for v in ordered if not is_prerelease(v)), ordered[0] if ordered else None)
