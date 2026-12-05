"""texwatch CLI entry point."""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

from . import __version__
from .compiler import Compiler
from .ui import banner, error, info, success, warn
from .viewer import find_viewer_command, open_pdf
from .watcher import DebouncedWatcher


def build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="texwatch",
        description=(
            "Watch a .tex file, recompile with pdflatex on change, and refresh "
            "the PDF — like a terminal-based Overleaf."
        ),
    )
    p.add_argument("tex", nargs="?", type=Path, help="the .tex file to watch")
    p.add_argument("--out", type=Path, default=None,
                   help="build directory (default: ./build next to the tex file)")
    p.add_argument("--engine", default="pdflatex",
                   choices=["pdflatex", "xelatex", "lualatex"],
                   help="LaTeX engine (default: pdflatex)")
    p.add_argument("--debounce", type=int, default=500, metavar="MS",
                   help="quiet period after last change before compiling (default: 500)")
    p.add_argument("--timeout", type=float, default=30.0, metavar="S",
                   help="kill hung compiles after this many seconds (default: 30)")
    p.add_argument("--open", dest="open_pdf", action="store_true", default=True,
                   help="open the PDF after first successful build (default)")
    p.add_argument("--no-open", dest="open_pdf", action="store_false",
                   help="do not open the PDF automatically")
    p.add_argument("--viewer", default=None, metavar="CMD",
                   help="custom viewer command; use {pdf} placeholder "
                        "(e.g. 'open -a Skim {pdf}')")
    p.add_argument("--once", action="store_true",
                   help="compile once and exit (no watching)")
    p.add_argument("--clean", action="store_true",
                   help="remove the build directory and exit")
    p.add_argument("--quiet", action="store_true",
                   help="only show errors")
    p.add_argument("--version", action="version", version=f"texwatch {__version__}")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_arg_parser().parse_args(argv)

    if args.clean:
        return _clean(args)

    if args.tex is None:
        build_arg_parser().error("the .tex file is required (or use --clean)")

    tex = args.tex.resolve()
    if tex.suffix != ".tex":
        warn(f"'{tex.name}' does not end in .tex — continuing anyway")
    if not tex.is_file():
        error(f"file not found: {tex}")
        return 2

    out_dir = (args.out or tex.parent / "build").resolve()
    compiler = Compiler(engine=args.engine, out_dir=out_dir, timeout=args.timeout)

    missing = compiler.check_engine()
    if missing:
        error(missing)
        return 2

    if args.clean:
        return _clean(args)

    if args.once:
        result = compiler.compile(tex)
        if result.ok:
            success(f"built {result.pdf_path} ({result.duration:.1f}s)")
            return 0
        error("compile failed")
        for e in result.errors:
            print(f"  {e}")
        return 1

    # --- watch mode ---------------------------------------------------------
    if args.quiet:
        import texwatch.ui as ui
        ui.success = lambda m: None  # type: ignore[assignment]
        ui.info = lambda m: None  # type: ignore[assignment]
        ui.dim = lambda m: None  # type: ignore[assignment]

    watcher = DebouncedWatcher(tex, compiler, debounce_ms=args.debounce)

    viewer_name = args.viewer or find_viewer_command()[1]
    from .deps import parse_deps
    banner(str(tex), str(out_dir), viewer_name, args.engine,
           len(parse_deps(tex)), args.debounce)

    watcher.start()

    if args.open_pdf:
        # open the existing PDF (if any) right away; refresh is handled by Skim,
        # or by the user's viewer. Also open after first successful compile.
        def open_when_ready(pdf: Path) -> None:
            human = open_pdf(pdf, args.viewer)
            if human:
                info(f"opened in {human}")

        existing = out_dir / (tex.stem + ".pdf")
        if existing.is_file():
            open_when_ready(existing)

    # hook: open PDF after first successful compile
    original_run = watcher._run_compile  # noqa: SLF001

    def run_compile_with_open() -> None:
        had_pdf = (out_dir / (tex.stem + ".pdf")).is_file()
        original_run()
        pdf = out_dir / (tex.stem + ".pdf")
        if args.open_pdf and pdf.is_file() and not had_pdf:
            human = open_pdf(pdf, args.viewer)
            if human:
                info(f"opened in {human}")

    watcher._run_compile = run_compile_with_open  # noqa: SLF001

    info("watching for changes…")
    watcher.wait()
    watcher.stop()
    info("stopped.")
    return 0


def _clean(args: argparse.Namespace) -> int:
    if args.tex is None:
        error("--clean requires a tex file (to locate the build dir)")
        return 2
    tex = args.tex.resolve()
    out_dir = (args.out or tex.parent / "build").resolve()
    if out_dir.is_dir():
        shutil.rmtree(out_dir)
        success(f"removed {out_dir}")
    else:
        info(f"nothing to clean at {out_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
