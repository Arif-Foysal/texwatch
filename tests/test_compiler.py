"""Tests for compiler log parsing and error dedup."""

from __future__ import annotations

from texwatch.compiler import parse_errors


def test_file_line_error() -> None:
    log = "./main.tex:27: Undefined control sequence."
    assert parse_errors(log) == ["./main.tex:27: Undefined control sequence."]


def test_bang_error_fallback() -> None:
    log = "! LaTeX Error: Missing \\begin{document}."
    errs = parse_errors(log)
    assert any("Missing" in e for e in errs)


def test_dedup() -> None:
    log = "./main.tex:5: File `x' not found.\n./main.tex:5: File `x' not found."
    assert len(parse_errors(log)) == 1


def test_empty_log() -> None:
    assert parse_errors("") == []
