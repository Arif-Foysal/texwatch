"""texwatch CLI entry point."""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

from . import __version__
from .compiler import Compiler
from .lock import DirLock, LockError
from .logging_util import setup_logging
from .revise import check_latexdiff, make_diff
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
    p.add_argument("--open", dest="open_pdf", action="store_true", default=False,
                   help="open the PDF after the first successful build")
    p.add_argument("--no-open", dest="open_pdf", action="store_false",
                   help="do not open the PDF automatically (default)")
    p.add_argument("--viewer", default=None, metavar="CMD",
                   help="custom viewer command; use {pdf} placeholder "
                        "(e.g. 'open -a Skim {pdf}')")
    p.add_argument("--once", action="store_true",
                   help="compile once and exit (no watching)")
    p.add_argument("--clean", action="store_true",
                   help="remove the build directory and exit")
    p.add_argument("--quiet", action="store_true",
                   help="only show errors")
    p.add_argument("--verbose", action="store_true",
                   help="debug output to stderr (for bug reports)")
    p.add_argument("--log-file", type=Path, default=None, metavar="FILE",
                   help="write a rotating debug log to FILE")
    p.add_argument("--poll", action="store_true",
                   help="use polling watcher (reliable on network mounts: "
                        "NFS/SMB — slower, but no inotify needed)")
    p.add_argument("--revise", type=Path, default=None, metavar="OLD.tex",
                   help="revision mode: diff against this baseline and also "
                        "produce a highlighted <stem>-diff.pdf")
    p.add_argument("--diff-type", default="UNDERLINE", metavar="T",
                   help="latexdiff markup type: UNDERLINE, CFONT, CHANGEBAR, "
                        "BOLD, PDFCOMMENT… (default: UNDERLINE)")
    p.add_argument("--highlight", choices=["yellow", "classic"], default="yellow",
                   help="revision markup style: yellow = yellow highlight for "
                        "additions + red strikethrough deletions (default); "
                        "classic = latexdiff's native style")
    p.add_argument("--diff-out", default=None, metavar="NAME",
                   help="basename for diff outputs (default: <stem>-diff)")
    p.add_argument("--no-diff", dest="make_diff", action="store_false", default=True,
                   help="in revision mode, suspend diffing (clean PDF only)")
    p.add_argument("--version", action="version", version=f"texwatch {__version__}")
    return p


def _build_pipeline(
    tex: Path,
    compiler: Compiler,
    baseline: Path | None,
    diff_type: str,
    diff_name: str | None,
    make_diff_enabled: bool = True,
    highlight: str = "yellow",
) -> int:
    """Compile tex (clean) and, in revision mode, the highlighted diff.

    Returns 0 if the clean compile succeeded, 1 otherwise. Diff failure is
    non-fatal and reported separately.
    """
    result = compiler.compile(tex)
    if not result.ok:
        error("compile failed")
        for e in result.errors:
            print(f"  {e}")
        if baseline is not None:
            warn("revision diff skipped (clean compile failed)")
        return 1

    success(f"built {result.pdf_path} ({result.duration:.1f}s)")
    status = 0

    if baseline is not None and make_diff_enabled:
        out_dir = compiler.out_dir or tex.parent
        name = diff_name or f"{tex.stem}-diff"
        diff_tex = out_dir / f"{name}.tex"
        d = make_diff(baseline, tex, diff_tex, diff_type=diff_type,
                      highlight=(highlight == "yellow"))
        if not d.ok:
            warn(f"diff generation failed (keeping last good {name}.pdf)")
            if d.error_msg:
                for line in d.error_msg.splitlines()[:5]:
                    print(f"  {line}")
            status = 0  # diff failure never fails the overall build
        else:
            # compile with cwd = source dir so relative figure paths resolve,
            # while outputs still land in the build dir
            dresult = compiler.compile(diff_tex, cwd=tex.parent)
            if dresult.ok:
                success(
                    f"built {dresult.pdf_path} "
                    f"({dresult.passes} pass{'es' if dresult.passes > 1 else ''}, "
                    f"{dresult.duration:.1f}s)"
                )
            else:
                warn(f"diff compile failed (keeping last good {name}.pdf)")
                for e in dresult.errors[:5]:
                    print(f"  {e}")
    return status


def main(argv: list[str] | None = None) -> int:
    args = build_arg_parser().parse_args(argv)

    setup_logging(verbose=args.verbose, log_file=args.log_file)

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

    # --- revision mode setup -------------------------------------------------
    baseline: Path | None = None
    if args.revise is not None:
        baseline = args.revise.resolve()
        if not baseline.is_file():
            error(f"baseline file not found: {baseline}")
            return 2
        missing_ld = check_latexdiff()
        if missing_ld:
            warn(f"{missing_ld} revision mode disabled; clean watching continues.")
            baseline = None

    if args.once:
        return _build_pipeline(
            tex, compiler, baseline, args.diff_type, args.diff_out, args.make_diff,
            highlight=args.highlight,
        )

    # --- watch mode ---------------------------------------------------------
    if args.quiet:
        import texwatch.ui as ui
        ui.success = lambda m: None  # type: ignore[assignment]
        ui.info = lambda m: None  # type: ignore[assignment]
        ui.dim = lambda m: None  # type: ignore[assignment]

    # single instance per build dir
    try:
        lock = DirLock(out_dir)
        lock.acquire()
    except LockError as e:
        error(str(e))
        return 3

    watcher = DebouncedWatcher(tex, compiler, debounce_ms=args.debounce, poll=args.poll)

    viewer_name = args.viewer or find_viewer_command()[1]
    from .deps import parse_deps
    revise_desc = f"diffing against {baseline.name} ({args.diff_type})" if baseline else "off"
    banner(str(tex), str(out_dir), viewer_name, args.engine,
           len(parse_deps(tex)), args.debounce, revise_desc)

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

    # hook: full pipeline (clean + diff) + open PDF after first success
    def run_compile_with_open() -> None:
        had_pdf = (out_dir / (tex.stem + ".pdf")).is_file()
        _build_pipeline(
            tex, compiler, baseline, args.diff_type, args.diff_out, args.make_diff,
            highlight=args.highlight,
        )
        pdf = out_dir / (tex.stem + ".pdf")
        if args.open_pdf and pdf.is_file() and not had_pdf:
            human = open_pdf(pdf, args.viewer)
            if human:
                info(f"opened in {human}")
        if args.open_pdf and baseline is not None:
            diff_pdf = out_dir / f"{args.diff_out or tex.stem + '-diff'}.pdf"
            if diff_pdf.is_file() and not had_pdf:
                open_pdf(diff_pdf, args.viewer)

    watcher._run_compile = run_compile_with_open  # noqa: SLF001

    info("watching for changes…")
    try:
        watcher.wait()
    except Exception:  # crash safety: clean report, never a raw traceback
        error("texwatch hit an unexpected error — please file an issue with "
              "the output of `texwatch --log-file tw.log ...`")
        import traceback
        traceback.print_exc()
        return 4
    finally:
        watcher.stop()
        with _suppress(LockError, OSError):
            lock.release()
    info("stopped.")
    return 0


def _suppress(*exc: type[BaseException]):
    import contextlib
    return contextlib.suppress(*exc)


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
