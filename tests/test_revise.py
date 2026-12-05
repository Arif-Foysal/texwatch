"""Tests for revise.py preamble injection."""

from __future__ import annotations

from texwatch.revise import _inject

BODY = (
    "\\documentclass{article}\n"
    "%DIF PREAMBLE EXTENSION ADDED BY LATEXDIFF\n"
    "\\providecommand{\\DIFadd}[1]{} %DIF PREAMBLE\n"
    "\\begin{document}\nhi\n\\end{document}\n"
)


def test_inject_before_begin_document() -> None:
    out = _inject(BODY, "INJECTED")
    assert "INJECTED" in out
    assert out.index("INJECTED") < out.index(r"\begin{document}")


def test_inject_without_marker() -> None:
    plain = "\\documentclass{article}\n\\begin{document}\n\\end{document}\n"
    out = _inject(plain, "INJECTED")
    assert "INJECTED" in out
    assert out.index("INJECTED") < out.index(r"\begin{document}")


def test_inject_idempotent_position() -> None:
    out = _inject(BODY, "A")
    out2 = _inject(out, "B")
    assert out2.index("B") < out2.index(r"\begin{document}")
