# wheelreach

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue.svg)](pyproject.toml)
[![No dependencies](https://img.shields.io/badge/dependencies-zero-brightgreen.svg)](pyproject.toml)

**Apple published a wheel your Python can't install — and their own source says it should work.**

Real case, still reproducible today: [`coreai-models==0.1.0`](https://github.com/apple/coreai-models/issues/96).
The wheel on PyPI declares `Requires-Python: >=3.14`, but the repo's
`python/pyproject.toml` says `requires-python = ">=3.11"` and `.python-version`
pins 3.11. Anyone on Python 3.11 or 3.12 gets a resolution failure for a
package the source claims to support. (The upstream issue was closed
2026-07-16, but PyPI artifacts are immutable — the published 0.1.0 wheel and
sdist still declare `>=3.14`, verified against the live PyPI JSON API.)

A second flavor of the same disease:
[pytorch/pytorch#186099](https://github.com/pytorch/pytorch/issues/186099) —
triton nightly wheels are built with `cp315` tags, but their `METADATA` still
says `Requires-Python: >=3.10,<3.15`, so pip rejects them on Python 3.15.

wheelreach checks that a package's *declared* Python support actually has
*installable* release files — the release-integrity question nobody's CI asks.

Part of the release-integrity series:
[readmeta](https://github.com/hahahahahahahahah6/readmeta) (did your README
render?), [wheeltruth](https://github.com/hahahahahahahahah6/wheeltruth) (did
your wheel ship complete?), [casecrash](https://github.com/hahahahahahahahah6/casecrash)
(will your filenames survive checkout?),
[tagtruth](https://github.com/hahahahahahahahah6/tagtruth) (does the tag match
the release?), wheelreach (can your Python actually install it?).

## Quickstart

```bash
pip install wheelreach
wheelreach check --package coreai-models --expected-python ">=3.11"
```

```
version  python  verdict                     wheel
-------  ------  --------------------------  ------------------------------------
0.1.0    3.11    BLOCKED_BY_REQUIRES_PYTHON  coreai_models-0.1.0-py3-none-any.whl
0.1.0    3.12    BLOCKED_BY_REQUIRES_PYTHON  coreai_models-0.1.0-py3-none-any.whl
0.1.0    3.13    BLOCKED_BY_REQUIRES_PYTHON  coreai_models-0.1.0-py3-none-any.whl
0.1.0    3.14    WHEEL_ELIGIBLE              coreai_models-0.1.0-py3-none-any.whl
0.1.0    3.15    WHEEL_ELIGIBLE              coreai_models-0.1.0-py3-none-any.whl

checked 5 version/python pairs, 3 problem(s): 0.1.0 on 3.11 (BLOCKED_BY_REQUIRES_PYTHON), ...
  0.1.0 / 3.11: wheel coreai_models-0.1.0-py3-none-any.whl exists for cp311 but Requires-Python '>=3.14' excludes Python 3.11
```

`--expected-python` declares which Pythons the project *intends* to support
(here, from the repo's own `pyproject.toml`). Without it, a blocked wheel is
reported as "excluded by metadata"; with it, targets outside the declared
range are `OUT_OF_SCOPE` instead of problems — a 3.10 exclusion isn't a bug
when the project only promises 3.11+.

Exit codes: `0` clean, `1` problems found, `2` errors (fetch failures, bad args).

## Verdicts

| Verdict | Meaning | Problem? |
|---|---|---|
| `WHEEL_ELIGIBLE` | a compatible wheel exists and metadata allows this Python | no |
| `BLOCKED_BY_REQUIRES_PYTHON` | a compatible wheel or the available sdist has `Requires-Python` that excludes this Python | yes |
| `NO_WHEEL` | no compatible wheel and no sdist published | yes |
| `NO_WHEEL_HAS_SDIST` | no compatible wheel, but an eligible sdist exists that might build | no (informational — pip can build it) |
| `UNKNOWN_METADATA` | `Requires-Python` could not be parsed; the check was impossible | yes |
| `OUT_OF_SCOPE` | outside `--expected-python`; a block here is not a bug | no |

The `NO_WHEEL` / `NO_WHEEL_HAS_SDIST` split is deliberate: "no wheel" and
"nothing installable at all" are different severities, and a checker that
treats sdist-only packages as failures cries wolf. Likewise `UNKNOWN_METADATA`
is a problem rather than a silent pass — "could not verify" must never look
like "it's fine."

Options:

```bash
wheelreach check --package <name> --version 1.2.3   # one version (default: latest stable)
wheelreach check --package <name> --all --limit 20  # newest 20 non-ignored versions
wheelreach check --package <name> --python 3.11     # single target Python
wheelreach check --package <name> --python-set 3.11,3.12
wheelreach check --package <name> --expected-python ">=3.11"  # scope BLOCKED verdicts
wheelreach check --package <name> --timeout 60      # HTTP timeout in seconds
wheelreach check --package <name> --format json
```

Config file (`pyproject.toml`):

```toml
[tool.wheelreach]
python_set = "3.11,3.12"
expected_python = ">=3.11"
ignore = ["2.0a1"]
```

## What wheelreach does not verify

The target model is CPython on Linux x86-64 — the most common CI/server
shape. macOS, Windows, ARM, and alternative interpreters are out of scope for
v0.2.0. Wheel-tag compatibility is syntactic (filename tags + metadata), not a
trial install: a passing check means pip *should* accept the file, not that the
code runs. `Requires-Python` clauses beyond `==/!=/>=/<=/>/</~=` (with optional
`.*` wildcards) are reported as `UNKNOWN_METADATA` rather than guessed.


The default targets are CPython 3.11 through 3.15. This model accepts
`musllinux` x86-64 wheels as Linux x86-64 reachability, and excludes
free-threaded CPython wheel tags. It does not check a particular Linux
distribution's libc or manylinux baseline.

PyPI files are evaluated using their own `Requires-Python` metadata. Yanked
files are excluded, and releases with no files are dropped entirely; a release
containing only yanked files remains visible. With `--all --limit N`, ignored
versions encountered before the Nth non-ignored version produce `IGNORED`
rows without consuming the limit. An explicit missing config file, invalid
TOML, unknown configuration keys, or incorrect value types are errors.
`--python` overrides the target set while retaining configured ignore and
expected-Python settings. `--all` and `--version` cannot be combined, and
`--limit` requires `--all`.

## Changelog

### 0.2.0

- Correct pairwise wheel tag matching, version ordering and specifier validation.
- Evaluate per-file metadata, yanked files and empty releases accurately; check
  sdist metadata and prioritize eligible wheels over unknown metadata.
- Enforce configuration validation, including on Python 3.9 and 3.10; add
  `--timeout` and update the default targets to Python 3.11–3.15.
- Injected PyPI fetch callables may accept `timeout` as a keyword; legacy
  one-argument callables remain supported.
