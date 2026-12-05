"""Compile LaTeX via pdflatex/xelatex/lualatex with multi-pass support and log parsing."""

from __future__ import annotations

import re
import shutil
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path

_PASS_MAX = 3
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
        self.out_dir = out_dir
        self.timeout = timeout

    def check_engine(self) -> str | None:
        """Return the engine binary path, or an error message."""
        path = shutil.which(self.engine)
        if path is None:
            return (
                f"'{self.engine}' not found on PATH. Install MacTeX "
                f"(https://www.tug.org/mactex/) or pass --engine."
            )
        return None

    def _run_once(self, tex_file: Path, cwd: Path | None = None) -> subprocess.CompletedProcess:
        cmd = [
            self.engine,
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
                try:
                    log_text += "\n" + log_file.read_text(
                        encoding="utf-8", errors="replace"
                    )
                except OSError:
                    pass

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
