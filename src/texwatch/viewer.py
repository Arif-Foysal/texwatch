"""Cross-platform PDF viewer detection and launch.

Priority per platform:
- macOS:    Skim (silent auto-refresh) -> Preview
- Linux:    Evince / Okular / Zathura / qpdfview (auto-reload) -> xdg-open
- Windows:  SumatraPDF (silent auto-refresh, no file lock) -> default handler
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

# (command template with {pdf}, human name) — first hit wins
_CANDIDATES: dict[str, list[tuple[list[str], str]]] = {
    "darwin": [
        (["open", "-a", "Skim", "{pdf}"], "Skim (auto-refresh)"),
        (["open", "{pdf}"], "Preview"),
    ],
    "linux": [
        (["evince", "{pdf}"], "Evince (auto-refresh)"),
        (["okular", "{pdf}"], "Okular (auto-refresh)"),
        (["zathura", "{pdf}"], "Zathura (auto-refresh)"),
        (["qpdfview", "{pdf}"], "qpdfview"),
        (["xdg-open", "{pdf}"], "xdg-open"),
    ],
    "win32": [
        # SumatraPDF never locks the file and reloads silently
        (
            [os.path.expandvars(r"%LOCALAPPDATA%\\SumatraPDF\\SumatraPDF.exe"), "{pdf}"],
            "SumatraPDF (auto-refresh)",
        ),
        (["SumatraPDF", "{pdf}"], "SumatraPDF (auto-refresh)"),
        (["cmd", "/c", "start", "", "{pdf}"], "system default"),
    ],
}


def _probe(cmd: list[str]) -> bool:
    """True if the command's executable can plausibly be launched."""
    exe = cmd[0]
    if "%" in exe or "$" in exe or os.sep in exe:
        return Path(os.path.expandvars(exe)).is_file()
    return shutil.which(exe) is not None


def find_viewer_command() -> tuple[list[str], str]:
    """Return (argv template with {pdf} placeholder, human-readable name)."""
    key = sys.platform if sys.platform in _CANDIDATES else (
        "win32" if os.name == "nt" else "linux"
    )
    for cmd, name in _CANDIDATES[key]:
        if _probe(cmd):
            return cmd, name
    # last resort per platform
    if key == "darwin":
        return (["open", "{pdf}"], "Preview")
    if key == "win32":
        return (["cmd", "/c", "start", "", "{pdf}"], "system default")
    return (["xdg-open", "{pdf}"], "xdg-open")


def open_pdf(pdf: Path, viewer: str | None) -> str | None:
    """Open *pdf* with *viewer* (a command string with {pdf}) or auto-detected.

    Returns the viewer's human name, or None if skipped/failed.
    """
    pdf = Path(pdf)
    if not pdf.is_file():
        return None
    if viewer:
        argv = [part.format(pdf=str(pdf)) for part in viewer.split()]
        human = viewer
    else:
        template, human = find_viewer_command()
        argv = [part.format(pdf=str(pdf)) for part in template]
    try:
        # detach: the viewer must not die with texwatch
        kwargs = {"capture_output": True, "check": False}
        if os.name == "nt":
            kwargs["creationflags"] = getattr(subprocess, "DETACHED_PROCESS", 0)
        subprocess.Popen(argv, **kwargs)
        return human
    except (FileNotFoundError, OSError):
        return None


def which_skim() -> bool:
    """macOS helper kept for back-compat."""
    if sys.platform != "darwin":
        return False
    return Path("/Applications/Skim.app").exists() or (
        (Path.home() / "Applications" / "Skim.app").exists()
    )
