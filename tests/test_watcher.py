"""Regression tests for the self-trigger loop (build dir must be ignored)."""

from __future__ import annotations

from pathlib import Path

from texwatch.watcher import _Handler


def _handler(build_dir: Path) -> _Handler:
    watched = {Path("/proj/main.tex"), Path("/proj/fig.pdf"), Path("/proj/s.bib")}
    return _Handler(lambda: None, watched, {build_dir})


def test_build_output_ignored() -> None:
    h = _handler(Path("/proj/build"))
    assert h._relevant("/proj/build/main.pdf") is False
    assert h._relevant("/proj/build/main.log") is False
    assert h._relevant("/proj/build/main.aux") is False


def test_nested_build_output_ignored() -> None:
    h = _handler(Path("/proj/build"))
    assert h._relevant("/proj/build/sub/fig.pdf") is False


def test_source_files_still_relevant() -> None:
    h = _handler(Path("/proj/build"))
    assert h._relevant("/proj/main.tex") is True
    assert h._relevant("/proj/fig.pdf") is True      # PDF figures still watched
    assert h._relevant("/proj/s.bib") is True


def test_unrelated_file_ignored() -> None:
    h = _handler(Path("/proj/build"))
    assert h._relevant("/proj/notes.txt") is False
    assert h._relevant("/other/main.tex") is False
