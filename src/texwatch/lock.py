"""Single-instance lock per build directory (best-effort, crash-safe)."""

from __future__ import annotations

import os
import sys
from pathlib import Path

_LOCK_NAME = ".texwatch.lock"


class LockError(RuntimeError):
    pass


class DirLock:
    """Advisory lock so two texwatch instances don't fight over a build dir.

    Uses O_EXCL create on all platforms; a stale lock (dead PID) is stolen.
    """

    def __init__(self, directory: Path):
        self.path = directory / _LOCK_NAME
        self._fd: int | None = None

    def acquire(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        try:
            fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            if self._stale():
                with _suppress(OSError):
                    self.path.unlink()
                try:
                    fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                except FileExistsError:
                    raise LockError(
                        f"another texwatch instance appears to be running "
                        f"(lock: {self.path}). Delete the lock file if that's wrong."
                    ) from None
            else:
                raise LockError(
                    f"another texwatch instance appears to be running "
                    f"(lock: {self.path}). Delete the lock file if that's wrong."
                ) from None
        os.write(fd, f"{os.getpid()}\n".encode())
        self._fd = fd

    def _stale(self) -> bool:
        """A lock is stale if its PID no longer exists."""
        try:
            pid = int(self.path.read_text().strip())
        except (OSError, ValueError):
            return True  # unreadable/corrupt -> treat as stale
        if sys.platform == "win32":
            # no os.kill(pid, 0) on Windows; assume stale after check via tasklist
            import subprocess
            out = subprocess.run(
                ["tasklist", "/FI", f"PID eq {pid}"],
                capture_output=True, text=True,
            )
            return str(pid) not in out.stdout
        try:
            os.kill(pid, 0)
            return False
        except ProcessLookupError:
            return True
        except PermissionError:
            return False  # exists, not ours

    def release(self) -> None:
        if self._fd is not None:
            with _suppress(OSError):
                os.close(self._fd)
            with _suppress(OSError):
                self.path.unlink()
            self._fd = None


class _suppress:
    """Minimal contextlib.suppress to keep imports light here."""

    def __init__(self, *exc: type[BaseException]):
        self._exc = exc

    def __enter__(self):
        return None

    def __exit__(self, et, ev, tb):
        return et is not None and issubclass(et, self._exc)
