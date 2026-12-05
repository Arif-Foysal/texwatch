"""Watch .tex + dependencies with debounce and single deferred recompile."""

from __future__ import annotations

import threading
import time
from pathlib import Path

from watchdog.events import FileSystemEvent, FileSystemEventHandler
from watchdog.observers import Observer
from watchdog.observers.api import BaseObserver

from .compiler import Compiler
from .deps import parse_deps
from .ui import dim, error_block, success


class _Handler(FileSystemEventHandler):
    def __init__(self, callback, watched: set[Path], ignore_dirs: set[Path]):
        self.callback = callback
        self.watched = watched
        self.ignore_dirs = ignore_dirs

    def _relevant(self, path: str) -> bool:
        p = Path(path)
        try:
            resolved = p.resolve()
        except OSError:
            resolved = p
        # never react to our own build outputs (prevents self-trigger loop)
        for d in self.ignore_dirs:
            if resolved == d or d in resolved.parents:
                return False
        return resolved in self.watched and resolved.suffix in {
            ".tex", ".bib", ".sty", ".cls", ".png", ".jpg", ".jpeg", ".pdf", ".eps"
        }

    def on_any_event(self, event: FileSystemEvent) -> None:
        if event.is_directory:
            return
        dest = getattr(event, "dest_path", None)
        paths = [event.src_path] + ([dest] if dest else [])
        if any(self._relevant(p) for p in paths if p):
            self.callback()


class DebouncedWatcher:
    """Watches a set of files; fires *action* once the tree is quiet."""

    def __init__(
        self,
        tex_file: Path,
        compiler: Compiler,
        debounce_ms: int = 500,
        poll: bool = False,
    ):
        self.tex_file = tex_file
        self.compiler = compiler
        self.debounce = debounce_ms / 1000.0

        if poll:
            # reliable on NFS/SMB/network mounts where inotify events don't propagate
            from watchdog.observers.polling import PollingObserver
            self._observer: BaseObserver = PollingObserver(timeout=1.0)
        else:
            self._observer = Observer()
        self._timer: threading.Timer | None = None
        self._lock = threading.Lock()

        self._compile_lock = threading.Lock()
        self._dirty = False
        self._stop = False

        self._deps: list[Path] = []
        self._watched: set[Path] = set()
        self._rescan_deps()

    # --- dependency management -------------------------------------------

    def _rescan_deps(self) -> None:
        deps = parse_deps(self.tex_file)
        self._deps = deps
        self._watched = {self.tex_file} | set(deps)

    # --- compile loop ------------------------------------------------------

    def _request_compile(self) -> None:
        with self._lock:
            if self._timer is not None:
                self._timer.cancel()
            self._timer = threading.Timer(self.debounce, self._fire)
            self._timer.daemon = True
            self._timer.start()

    def _fire(self) -> None:
        with self._lock:
            self._timer = None
        if not self._compile_lock.acquire(blocking=False):
            # a compile is running — mark dirty, it will re-run after
            with self._lock:
                self._dirty = True
            dim("change detected during compile — will recompile after")
            return
        try:
            self._run_compile()
            while True:
                with self._lock:
                    if not self._dirty or self._stop:
                        self._dirty = False
                        break
                    self._dirty = False
                self._run_compile()
        finally:
            self._compile_lock.release()

    def _run_compile(self) -> None:
        result = self.compiler.compile(self.tex_file)
        # refresh deps after each compile (new \input may have appeared)
        self._rescan_deps()
        if result.ok:
            success(
                f"rebuilt {result.pdf_path} "
                f"({result.passes} pass{'es' if result.passes > 1 else ''}, "
                f"{result.duration:.1f}s)"
            )
        else:
            error_block(result.errors, pdf_kept=result.pdf_path is not None)

    # --- lifecycle ---------------------------------------------------------

    def start(self) -> None:
        # our own output dir (and its parents' .tex build dirs) must never
        # trigger compiles — otherwise inotify/ReadDirectoryChangesW see the
        # PDF we just wrote and recompile forever (self-trigger loop)
        ignore = {self.compiler.out_dir} if self.compiler.out_dir else set()
        for d in {self.tex_file.parent} | {p.parent for p in self._deps}:
            handler = _Handler(self._request_compile, self._watched, ignore)
            self._observer.schedule(handler, str(d), recursive=False)
        self._observer.daemon = True
        self._observer.start()

    def stop(self) -> None:
        with self._lock:
            self._stop = True
            if self._timer is not None:
                self._timer.cancel()
        self._observer.stop()
        self._observer.join(timeout=2)

    def wait(self) -> None:
        try:
            while self._observer.is_alive():
                time.sleep(0.5)
        except KeyboardInterrupt:
            pass
