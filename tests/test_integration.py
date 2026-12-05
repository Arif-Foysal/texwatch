"""Integration tests: full pipeline against real pdflatex (skipped if absent)."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from texwatch.compiler import Compiler
from texwatch.revise import make_diff

HAS_TEX = shutil.which("pdflatex") is not None or Path(
    "/Library/TeX/texbin/pdflatex"
).is_file()

DOC_V1 = r"""\documentclass{article}
\begin{document}
Hello world.
\end{document}
"""
DOC_V2 = r"""\documentclass{article}
\begin{document}
Hello brave new world.
\end{document}
"""


@pytest.mark.skipif(not HAS_TEX, reason="pdflatex not installed")
def test_full_compile(tmp_path: Path) -> None:
    tex = tmp_path / "t.tex"
    tex.write_text(DOC_V2, encoding="utf-8")
    out = tmp_path / "build"
    c = Compiler(out_dir=out)
    assert c.check_engine() is None
    r = c.compile(tex)
    assert r.ok and r.pdf_path is not None and r.pdf_path.is_file()


@pytest.mark.skipif(not HAS_TEX, reason="pdflatex not installed")
def test_error_isolation(tmp_path: Path) -> None:
    tex = tmp_path / "t.tex"
    tex.write_text("\\documentclass{article}\\begin{document}\\badcmd\n\\end{document}",
                   encoding="utf-8")
    c = Compiler(out_dir=tmp_path / "build")
    c.check_engine()
    r = c.compile(tex)
    assert not r.ok and r.errors


@pytest.mark.skipif(not shutil.which("latexdiff"), reason="latexdiff not installed")
def test_diff_and_highlighted_compile(tmp_path: Path) -> None:
    v1 = tmp_path / "v1.tex"
    v2 = tmp_path / "v2.tex"
    v1.write_text(DOC_V1, encoding="utf-8")
    v2.write_text(DOC_V2, encoding="utf-8")
    out = tmp_path / "build"
    out.mkdir()
    d = make_diff(v1, v2, out / "diff.tex", highlight=True)
    assert d.ok
    text = (out / "diff.tex").read_text(encoding="utf-8")
    assert "texwatch revision highlighting" in text
    c = Compiler(out_dir=out)
    c.check_engine()
    r = c.compile(out / "diff.tex")
    assert r.ok, r.errors
