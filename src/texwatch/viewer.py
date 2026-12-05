"""Open the generated PDF, preferring Skim (auto-refresh) on macOS."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

_SKIM_PATHS = [
    Path("/Applications/Skim.app"),
    Path.home() / "Applications" / "Skim.app",
]


def find_viewer_command() -> tuple[list[str], str]:
    """Return (command template, human-readable name).

    The template contains a '{pdf}' placeholder.
    """
    for p in _SKIM_PATHS:
        if p.exists():
            return (["open", "-a", "Skim", "{pdf}"], "Skim (auto-refresh)")
    return (["open", "-g", "{pdf}"], "Preview (background)")


def open_pdf(pdf: Path, viewer: str | None) -> str | None:
    """Open *pdf*. Returns a short description of the viewer used, or None on skip."""
    if not pdf.is_file():
        return None
    if viewer:
        cmd = [part.format(pdf=str(pdf)) for part in viewer.split()]
        human = viewer
    else:
        template, human = find_viewer_command()
        cmd = [part.format(pdf=str(pdf)) for part in template]
    try:
        subprocess.run(cmd, check=False, capture_output=True)
        return human
    except FileNotFoundError:
        return None


def which_skim() -> bool:
    return any(p.exists() for p in _SKIM_PATHS) or shutil.which("Skim") is not None
