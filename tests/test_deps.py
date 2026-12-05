"""Tests for deps.parse_deps."""

from __future__ import annotations

from pathlib import Path

from texwatch.deps import parse_deps


def _mk(tmp_path: Path, rel: str, content: str) -> Path:
    p = tmp_path / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")
    return p


def test_input_with_and_without_ext(tmp_path: Path) -> None:
    _mk(tmp_path, "main.tex", r"\input{intro}\include{body}")
    intro = _mk(tmp_path, "intro.tex", "hi")
    body = _mk(tmp_path, "body.tex", "hi")
    deps = parse_deps(tmp_path / "main.tex")
    assert intro in deps and body in deps


def test_graphics_and_bib(tmp_path: Path) -> None:
    _mk(tmp_path, "main.tex", r"\includegraphics{figs/x.png}\bibliography{refs}")
    fig = _mk(tmp_path, "figs/x.png", "png")
    bib = _mk(tmp_path, "refs.bib", "@article{a, title={t}}")
    deps = parse_deps(tmp_path / "main.tex")
    assert fig in deps and bib in deps


def test_comments_ignored(tmp_path: Path) -> None:
    _mk(tmp_path, "main.tex", "% \\input{ghost}\n\\input{real}")
    _mk(tmp_path, "real.tex", "x")
    deps = parse_deps(tmp_path / "main.tex")
    assert all(p.name != "ghost.tex" for p in deps)
    assert any(p.name == "real.tex" for p in deps)


def test_recursive_and_cycles(tmp_path: Path) -> None:
    _mk(tmp_path, "a.tex", r"\input{b}")
    _mk(tmp_path, "b.tex", r"\input{a}")  # cycle must not hang
    deps = parse_deps(tmp_path / "a.tex")
    assert (tmp_path / "b.tex").resolve() in deps


def test_missing_dep_skipped(tmp_path: Path) -> None:
    _mk(tmp_path, "main.tex", r"\input{does-not-exist}")
    assert parse_deps(tmp_path / "main.tex") == []


def test_subdir_inputs(tmp_path: Path) -> None:
    _mk(tmp_path, "main.tex", r"\input{sections/intro}")
    intro = _mk(tmp_path, "sections/intro.tex", "x")
    deps = parse_deps(tmp_path / "main.tex")
    assert intro in deps
