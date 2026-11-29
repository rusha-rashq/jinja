# HW3: fix for Jinja issue #2069

This branch (`hw3-fix-2069`) is a fix for issue #2069
(`meta.find_undeclared_variables` reports variables that are set on every
branch of an `if`) on top of the unmodified Jinja 3.1.6 release (tag `3.1.6`).

## Setup

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -e . pytest trio   # trio is needed by the async tests
```

Tested on Python 3.14.

## The bug

```python
from jinja2 import Environment, meta

env = Environment()

template = """\
{% if control == 'something' %}
    {% set output = 1 %}
{% elif control == 'something else' %}
    {% set output = 2 %}
{% else %}
    {% set output = 3 %}
{% endif %}
{{ output }}
"""
print(meta.find_undeclared_variables(env.parse(template)))
```

- Expected: `{'control'}`. `output` is set on every path, so it never comes
  from the context.
- Actual on 3.1.6: `{'control', 'output'}`.

Cause: the fix for #1253 made `Symbols.branch_update` in
`src/jinja2/idtracking.py` mark every name stored in an `if` as a context
`resolve`, even when every branch stores it. `visit_If` also passed all
`elif`s as one nested group that always looked partial. The fix skips the
`resolve` only when the name is stored on every path (each `elif` counted
separately, with an `else`) and no branch reads it before storing it. The
#1253 case and the partial-assignment cases keep their behavior.

## Where the changes are

| What | Where |
|---|---|
| The fix | commit `d403bbb`, `src/jinja2/idtracking.py` |
| Reproduction tests (fail on 3.1.6) | commit `a20e55f`, `tests/test_api.py` |
| Validation tests | commit `8bec076`, `tests/test_api.py` |
| Evidence files | `hw3/` (issue text, baseline and before/after test output, diagnostic script `diag_2069.py`) |

To view the whole patch to `src/`:

```sh
git diff 3.1.6 hw3-fix-2069 -- src/
```

## Reproducing the original failure

Temporarily restore the original `idtracking.py`, run the tests, then restore
the fix:

```sh
git checkout 3.1.6 -- src/jinja2/idtracking.py
python -m pytest tests/test_api.py -k "undeclared or if_branch_set_render"   # 13 fail on 3.1.6
git checkout HEAD -- src/jinja2/idtracking.py
```

## Running the tests with the fix

```sh
# targeted tests (58 pass)
python -m pytest tests/test_api.py -k "undeclared or if_branch_set_render"

# the #1253 regression test (1 passes)
python -m pytest tests/test_regression.py -k all_if_branches

# full suite (966 pass; the baseline before this work was 909)
python -m pytest
```
