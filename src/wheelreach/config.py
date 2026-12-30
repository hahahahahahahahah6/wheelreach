"""Load strict [tool.wheelreach] configuration."""
from __future__ import annotations
import ast
import os
import re
try:
    import tomllib
except ImportError:
    tomllib = None


class ConfigError(ValueError):
    """Configuration is missing or invalid."""


def find_default_config() -> str | None:
    path = os.path.join(os.getcwd(), 'pyproject.toml')
    return path if os.path.isfile(path) else None


def _fallback(text: str) -> dict:
    # Restrict the fallback to the supported table and its simple value types.
    section = False
    found = False
    entries = []
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith('[') and not stripped.startswith('[['):
            if re.fullmatch(r'\[\s*tool\.wheelreach\s*\]\s*(?:#.*)?', stripped):
                if found:
                    raise ConfigError('duplicate tool.wheelreach table')
                found = section = True
            else:
                section = False
        elif section:
            entries.append(line)
    source = '\n'.join(entries)
    result = {}
    pos = 0
    pattern = re.compile(r'''\s*(?:\#[^\n]*\n\s*)*([A-Za-z_][\w-]*)\s*=\s*("(?:[^"\\]|\\.)*"|'[^']*'|\[(?:[^\]"']|"(?:[^"\\]|\\.)*"|'[^']*')*\])\s*(?:\#[^\n]*)?(?:\n|$)''', re.S)
    while source[pos:].strip():
        m = pattern.match(source, pos)
        if not m:
            raise ConfigError('cannot parse tool.wheelreach table')
        key, value = m.groups()
        if key in result:
            raise ConfigError(f'duplicate config key {key}')
        try:
            result[key] = ast.literal_eval(value)
        except (ValueError, SyntaxError) as exc:
            raise ConfigError(f'invalid config key {key}') from exc
        pos = m.end()
    return result


def load_config_file(path: str) -> dict:
    try:
        with open(path, 'rb') as fh:
            raw = fh.read()
        if tomllib is not None:
            data = tomllib.loads(raw.decode('utf-8'))
            tool = data.get('tool', {})
            if not isinstance(tool, dict):
                raise ConfigError('tool must be a table')
            values = tool.get('wheelreach', {})
        else:
            values = _fallback(raw.decode('utf-8'))
    except (OSError, ValueError, UnicodeError) as exc:
        if isinstance(exc, ConfigError):
            raise
        raise ConfigError(f'cannot load config {path!r}: {exc}') from exc
    if not isinstance(values, dict):
        raise ConfigError('tool.wheelreach must be a table')
    cfg = {'python_set': None, 'ignore': [], 'expected_python': None}
    for key, value in values.items():
        if key not in cfg:
            raise ConfigError(f'unknown config key {key!r}')
        if key == 'ignore':
            if not isinstance(value, list) or not all(isinstance(x, str) for x in value):
                raise ConfigError('config key ignore must be a list of strings')
        elif not isinstance(value, str):
            raise ConfigError(f'config key {key} must be a string')
        cfg[key] = value
    return cfg


def merge_config(file_config: dict, cli_python_set: str | None, cli_ignore: list,
                 cli_expected_python: str | None = None) -> dict:
    return {'python_set': cli_python_set or file_config.get('python_set'),
            'ignore': list(cli_ignore) + list(file_config.get('ignore') or []),
            'expected_python': cli_expected_python or file_config.get('expected_python')}
