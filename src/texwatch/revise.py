"""Revision mode: latexdiff-based change highlighting against a baseline."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

from .ui import error, info, warn

_DIFF_TIMEOUT = 30.0


@dataclass
class DiffResult:
    ok: bool
    diff_tex: Path | None
    error_msg: str | None = None


def check_latexdiff() -> str | None:
    """Return error message if latexdiff is unavailable."""
    if shutil.which("latexdiff") is None:
        return (
            "latexdiff not found on PATH. It ships with MacTeX — check "
            "/Library/TeX/texbin, or install via `brew install latexdiff`."
        )
    return None


def make_diff(
    baseline: Path,
    revised: Path,
    out_tex: Path,
    diff_type: str = "UNDERLINE",
    flatten: bool = True,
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

    out_tex.parent.mkdir(parents=True, exist_ok=True)
    out_tex.write_text(proc.stdout, encoding="utf-8")
    return DiffResult(True, out_tex, None)
