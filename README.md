# texwatch

Terminal-based Overleaf: watch a `.tex` file, recompile automatically on change,
and keep the PDF refreshed — while you edit in your own editor.

```
texwatch main.tex
```

## Features

- **Debounced auto-compile** — waits 500 ms (configurable) after the last save
  before recompiling, and never piles up compiles (one deferred rebuild max).
- **Multi-pass** — automatically reruns pdflatex to resolve cross-references
  and citations (up to 3 passes).
- **Dependency tracking** — also watches `\input`, `\include`,
  `\includegraphics`, `\bibliography`, `\lstinputlisting` files, recursively.
- **Clean build dir** — `.aux/.log/.out/.pdf` artifacts go to `build/` by
  default, keeping your source folder tidy.
- **Error pretty-printing** — LaTeX errors shown with file:line; your last
  good PDF stays untouched on failure.
- **Skim auto-refresh** — if [Skim](https://skim-app.sourceforge.io/) is
  installed, the PDF refreshes silently; otherwise falls back to Preview
  (opens in the background).

## Install

Requires Python 3.9+ and a TeX distribution (e.g. MacTeX).

```sh
pipx install ./texwatch        # or: pip install ./texwatch
```

## Usage

```sh
texwatch main.tex                     # watch & compile, open PDF
texwatch main.tex --no-open           # don't open a viewer
texwatch main.tex --out _build        # custom build dir
texwatch main.tex --engine xelatex    # different engine
texwatch main.tex --debounce 1000     # 1 s quiet period
texwatch main.tex --once              # compile once, exit
texwatch main.tex --clean             # remove build dir
texwatch main.tex --viewer 'open -a Skim {pdf}'   # custom viewer
```

## Demo project

```sh
cd texwatch/examples
texwatch main.tex
```

Edit `sections/intro.tex` in another window — the PDF rebuilds within a
second and Skim/Preview refreshes.

## How it works

1. `watchdog` (FSEvents on macOS) monitors the main file and all parsed deps.
2. Every change resets a debounce timer; when it fires, one compile runs.
3. If files change *during* a compile, exactly one recompile is queued.
4. The compile log is parsed for errors and "Rerun" hints (multi-pass).
