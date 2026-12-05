# Contributing

- **Dev setup**: `pip install -e ".[dev]"` in a venv.
- **Style**: `ruff check src tests` must pass; type-friendly Python 3.9+.
- **Tests**: `pytest` — add unit tests for parsers/registry changes; mark
  TeX-dependent tests with the existing skipif guards.
- **Platform changes**: any change to viewer/engine discovery must be covered
  by a test in `tests/test_viewer.py` / mocked in CI's 3-OS matrix.
- **Commits**: small, imperative ("Add X", "Fix Y"); PRs to `main`.
