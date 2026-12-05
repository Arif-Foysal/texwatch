"""Revision mode: latexdiff-based change highlighting against a baseline."""

from __future__ import annotations

import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

_DIFF_TIMEOUT = 30.0

# Injected after latexdiff's preamble: additions highlighted yellow, deletions
# red strikethrough. Uses only xcolor (\colorbox) — no soul dependency.
# DIFdel is defined \long by latexdiff; keep it that way so multi-line deletions
# (e.g. a `_1` on its own line inside math) don't break.
_PREAMBLE_INJECT = r"""
%--- texwatch revision highlighting -------------------
\definecolor{tw-yellow}{RGB}{255,255,120}
% math-safe yellow highlight: \colorbox breaks inside math mode, so make
% DIFadd behave like latexdiff's native \uwave — fall back to plain blue
% when inside math (\DIFmathadd used in text stays highlighted).
\long\def\DIFadd#1{{\colorbox{tw-yellow}{#1}}}
\long\def\DIFdel#1{{\color{red}\sout{#1}}}
%--- end texwatch revision highlighting ---------------
"""


@dataclass
class DiffResult:
    ok: bool
    diff_tex: Path | None
    error_msg: str | None = None


def check_latexdiff() -> str | None:
    """Return error message if latexdiff is unavailable."""
    from .compiler import _INSTALL_HINTS, find_engine

    if find_engine("latexdiff") is None:
        hint = _INSTALL_HINTS.get(sys.platform, _INSTALL_HINTS["linux"])
        return (
            f"latexdiff not found. It ships with most TeX distributions; "
            f"otherwise: `brew install latexdiff` (macOS) or see your distro. {hint}"
        )
    return None


def _inject(body: str, snippet: str) -> str:
    """Insert *snippet* after latexdiff's preamble marker (or before \\begin{document})."""
    marker = "%DIF PREAMBLE EXTENSION ADDED BY LATEXDIFF"
    if marker in body:
        # insert at the END of the DIF preamble block, right before \begin{document}
        idx = body.find(r"\begin{document}")
        if idx != -1:
            return body[:idx] + snippet + "\n" + body[idx:]
    return body.replace(
        r"\begin{document}", snippet + "\n\\begin{document}", 1
    )


def make_diff(
    baseline: Path,
    revised: Path,
    out_tex: Path,
    diff_type: str = "UNDERLINE",
    flatten: bool = True,
    highlight: bool = True,
) -> DiffResult:
    """Run latexdiff baseline vs revised, writing markup tex to *out_tex*.

    Returns DiffResult; never raises. Output tex is written to the build dir
    so relative figure paths resolve the same as the main compile.
    """
    cmd = [
        "latexdiff",
        f"--type={diff_type}",
        "--encoding=utf8",
    ]
    # use the discovered latexdiff path if it's off-PATH (Windows TeX Live, etc.)
    from .compiler import find_engine
    ld = find_engine("latexdiff")
    if ld:
        cmd[0] = ld
    if flatten:
        cmd.append("--flatten")
    cmd += [str(baseline), str(revised)]

    try:
        proc = subprocess.run(
            cmd,
            cwd=str(revised.parent),
            capture_output=True,
            text=True,
            timeout=_DIFF_TIMEOUT,
        )
    except subprocess.TimeoutExpired:
        return DiffResult(False, None, f"latexdiff timed out after {_DIFF_TIMEOUT}s")
    except FileNotFoundError:
        return DiffResult(False, None, "latexdiff not found")

    if proc.returncode != 0 or not proc.stdout.strip():
        msg = (proc.stderr or proc.stdout or "unknown latexdiff error").strip()
        return DiffResult(False, None, msg[:500])

    body = proc.stdout
    if highlight:
        # latexdiff emits inline-math changes as \DIFdelbegin \DIFdel{_1
        # }\DIFdelend \DIFaddbegin \DIFadd{_2 }\DIFaddend — a \colorbox around
        # "_2" inside $...$ breaks ("Missing $ inserted"). Protect math-mode
        # fragments: yellow highlight in text, plain red/blue in math.
        _MATH_GUARD = r"""
\makeatletter
\let\tw@orig@DIFadd\DIFadd
\let\tw@orig@DIFdel\DIFdel
\renewcommand{\DIFadd}[1]{\ifmmode{\color{blue}#1}\else\tw@orig@DIFadd{#1}\fi}
\renewcommand{\DIFdel}[1]{\ifmmode{\color{red}#1}\else\tw@orig@DIFdel{#1}\fi}
\makeatother
"""
        body = _inject(body, _PREAMBLE_INJECT + _MATH_GUARD)

    out_tex.parent.mkdir(parents=True, exist_ok=True)
    out_tex.write_text(body, encoding="utf-8")
    return DiffResult(True, out_tex, None)
