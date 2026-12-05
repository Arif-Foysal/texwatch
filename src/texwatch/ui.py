"""Small ANSI terminal UI helpers."""

from __future__ import annotations

import sys

_RESET = "\033[0m"
_BOLD = "\033[1m"
_GREEN = "\033[32m"
_RED = "\033[31m"
_YELLOW = "\033[33m"
_CYAN = "\033[36m"
_DIM = "\033[2m"


def _no_color() -> bool:
    return not sys.stdout.isatty()


def info(msg: str) -> None:
    if _no_color():
        print(msg, flush=True)
    else:
        print(f"{_CYAN}ℹ{_RESET} {msg}", flush=True)


def success(msg: str) -> None:
    if _no_color():
        print(msg, flush=True)
    else:
        print(f"{_GREEN}{_BOLD}✓{_RESET} {msg}", flush=True)


def warn(msg: str) -> None:
    if _no_color():
        print(msg, flush=True)
    else:
        print(f"{_YELLOW}⚠{_RESET} {msg}", flush=True)


def error(msg: str) -> None:
    if _no_color():
        print(msg, flush=True)
    else:
        print(f"{_RED}{_BOLD}✗{_RESET} {msg}", flush=True)


def dim(msg: str) -> None:
    if _no_color():
        print(msg, flush=True)
    else:
        print(f"{_DIM}{msg}{_RESET}", flush=True)


def error_block(errors: list[str], pdf_kept: bool) -> None:
    error("compile failed")
    for e in errors:
        if _no_color():
            print(f"  {e}", flush=True)
        else:
            print(f"  {_RED}{e}{_RESET}", flush=True)
    if pdf_kept:
        dim("  (keeping last successful PDF)")


def banner(tex: str, out: str, viewer: str, engine: str, deps: int, debounce_ms: int,
           revise: str = "off") -> None:
    print(f"""
{_BOLD}texwatch{_RESET} — watching {tex}
  engine    : {engine}
  output    : {out}
  viewer    : {viewer} (pass --open to launch)
  deps      : {deps} file(s) also watched
  debounce  : {debounce_ms} ms
  revise    : {revise}

{_DIM}Ctrl-C to stop.{_RESET}
""", flush=True)
