"""Tests for the cross-platform viewer registry (mocked probes)."""

from __future__ import annotations

from unittest import mock

from texwatch import viewer


def test_macos_priority() -> None:
    with mock.patch.object(viewer.sys, "platform", "darwin"), \
         mock.patch.object(viewer, "_probe", side_effect=lambda c: "Skim" in " ".join(c)):
        cmd, name = viewer.find_viewer_command()
        assert "Skim" in cmd


def test_macos_fallback_preview() -> None:
    with mock.patch.object(viewer.sys, "platform", "darwin"), \
         mock.patch.object(viewer, "_probe", return_value=False):
        cmd, name = viewer.find_viewer_command()
        assert cmd == ["open", "{pdf}"]


def test_linux_fallback_xdg() -> None:
    with mock.patch.object(viewer.sys, "platform", "linux"), \
         mock.patch.object(viewer, "_probe", return_value=False):
        cmd, name = viewer.find_viewer_command()
        assert cmd[0] == "xdg-open"


def test_windows_sumatra_var_expansion() -> None:
    with mock.patch.object(viewer.sys, "platform", "win32"), \
         mock.patch.object(viewer, "_probe", side_effect=lambda c: "start" not in c):
        cmd, name = viewer.find_viewer_command()
        assert any("SumatraPDF" in p for p in cmd)


def test_unknown_platform_defaults_linux() -> None:
    with mock.patch.object(viewer.sys, "platform", "freebsd14"), \
         mock.patch.object(viewer, "_probe", return_value=False):
        cmd, name = viewer.find_viewer_command()
        assert cmd[0] == "xdg-open"


def test_custom_viewer_string() -> None:
    # open_pdf with explicit viewer builds argv from the string
    with mock.patch.object(viewer.subprocess, "Popen") as popen, \
         mock.patch.object(viewer.Path, "is_file", return_value=True):
        viewer.open_pdf("/tmp/x.pdf", "myviewer {pdf} --flag")
        argv = popen.call_args[0][0]
        assert argv == ["myviewer", "/tmp/x.pdf", "--flag"]
