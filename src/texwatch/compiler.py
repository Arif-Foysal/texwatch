"""Compile LaTeX via pdflatex/xelatex/lualatex with multi-pass support and log parsing."""

from __future__ import annotations

import contextlib
import os
import re
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

_PASS_MAX = 3

# Platform-specific TeX discovery, checked after PATH.
_TEX_DIRS: list[Path] = []
if sys.platform == "darwin":
    _TEX_DIRS = [Path("/Library/TeX/texbin"), Path("/usr/local/bin")]
elif sys.platform == "win32":
    _TEX_DIRS = [
        Path(os.path.expandvars(r"%LOCALAPPDATA%\Programs\MiKTeX\miktex\bin\x64")),
        Path(os.path.expandvars(r"%APPDATA%\MiKTeX\miktex\bin\x64")),
        Path(r"C:\Program Files\MiKTeX\miktex\bin\x64"),
    ]
    # TeX Live year dirs
    for root in (Path(r"C:\texlive"),):
        if root.is_dir():
            _TEX_DIRS.extend(sorted(root.glob(r"*\bin\windows"), reverse=True))
else:  # linux & other unix
    _TEX_DIRS = [Path("/usr/local/bin")]
    tl = Path("/usr/local/texlive")
    if tl.is_dir():
        _TEX_DIRS.extend(
            sorted(tl.glob("*/bin/x86_64-linux"), reverse=True)
        )


def find_engine(engine: str) -> str | None:
    """Locate *engine* on PATH or in known TeX install dirs. Returns path or None."""
    found = shutil.which(engine)
    if found:
        return found
    for d in _TEX_DIRS:
        cand = d / engine
        if cand.is_file():
            return str(cand)
        # Windows: engines are .exe
        cand_exe = d / f"{engine}.exe"
        if cand_exe.is_file():
            return str(cand_exe)
    return None


_INSTALL_HINTS = {
    "darwin": (
        "Install MacTeX: https://www.tug.org/mactex/ "
        "(or `brew install --cask mactex-no-gui`)"
    ),
    "linux": (
        "Install TeX Live: `sudo apt install texlive-latex-extra "
        "texlive-fonts-recommended` (Debian/Ubuntu)"
    ),
    "win32": (
        "Install MiKTeX: https://miktex.org/download "
        "(adds engines to PATH optionally)"
    ),
}

_RERUN_HINTS = (
    "Rerun to get cross-references",
    "Rerun to get citations",
    "Label(s) may have changed",
    "Please rerun LaTeX",
)

_ERROR_RE = re.compile(
    r"^!.*$|^.*:\d+:\s.*", re.MULTILINE
)
_ERROR_LINE_RE = re.compile(
    r"(?m)^(.+?\.(?:tex|sty|cls)):(\d+):\s*(.*)$|^(!\s*.*)$"
)


@dataclass
class CompileResult:
    ok: bool
    pdf_path: Path | None
    passes: int
    duration: float
    errors: list[str] = field(default_factory=list)


class Compiler:
    def __init__(
        self,
        engine: str = "pdflatex",
        out_dir: Path | None = None,
        timeout: float = 30.0,
    ):
        self.engine = engine
        self.engine_path: str | None = None
        self.out_dir = out_dir
        self.timeout = timeout

    def check_engine(self) -> str | None:
        """Resolve the engine binary; return an error message if unavailable."""
        path = find_engine(self.engine)
        if path is None:
            hint = _INSTALL_HINTS.get(sys.platform, _INSTALL_HINTS["linux"])
            return (
                f"'{self.engine}' not found on PATH or in known TeX locations. "
                f"{hint} Or pass --engine."
            )
        self.engine_path = path
        return None

    def _run_once(
        self, tex_file: Path, cwd: Path | None = None
    ) -> subprocess.CompletedProcess:
        cmd = [
            self.engine_path or self.engine,
            "-interaction=nonstopmode",
            "-halt-on-error",
            "-file-line-error",
            f"-output-directory={self.out_dir or tex_file.parent}",
            str(tex_file) if cwd is not None else tex_file.name,
        ]
        return subprocess.run(
            cmd,
            cwd=cwd or tex_file.parent,
            capture_output=True,
            text=True,
            timeout=self.timeout,
        )

    def compile(self, tex_file: Path, cwd: Path | None = None) -> CompileResult:
        tex_file = tex_file.resolve()
        if self.out_dir is not None:
            self.out_dir.mkdir(parents=True, exist_ok=True)

        start = time.monotonic()
        errors: list[str] = []
        passes = 0
        pdf_path = None

        for _ in range(_PASS_MAX):
            passes += 1
            try:
                proc = self._run_once(tex_file, cwd=cwd)
            except subprocess.TimeoutExpired:
                return CompileResult(
                    False, None, passes, time.monotonic() - start,
                    [f"compile timed out after {self.timeout}s"],
                )

            log_text = proc.stdout or ""
            log_file = (self.out_dir or tex_file.parent) / (
                tex_file.stem + ".log"
            )
            if log_file.is_file():
                with contextlib.suppress(OSError):
                    log_text += "\n" + log_file.read_text(
                        encoding="utf-8", errors="replace"
                    )

            candidate = (self.out_dir or tex_file.parent) / (
                tex_file.stem + ".pdf"
            )
            pdf_path = candidate if candidate.is_file() else None

            if proc.returncode != 0:
                errors = parse_errors(log_text)
                return CompileResult(
                    False, pdf_path, passes, time.monotonic() - start, errors
                )

            if not any(h in log_text for h in _RERUN_HINTS):
                break  # references stable; done

        return CompileResult(
            True, pdf_path, passes, time.monotonic() - start, errors
        )


def parse_errors(log_text: str) -> list[str]:
    """Extract file:line + message pairs from a LaTeX log."""
    errors: list[str] = []
    for match in _ERROR_LINE_RE.finditer(log_text):
        file, line, msg, bang = match.groups()
        if bang:
            errors.append(bang.strip())
        else:
            errors.append(f"{file}:{line}: {msg.strip()}")
    if not errors:
        # fall back to any line starting with "!"
        for m in re.finditer(r"(?m)^(!.+)$", log_text):
            errors.append(m.group(1).strip())
    # de-duplicate, preserve order, skip noisy repeats
    seen: set[str] = set()
    unique: list[str] = []
    for e in errors:
        if e not in seen:
            seen.add(e)
            unique.append(e)
    return unique[:10]
