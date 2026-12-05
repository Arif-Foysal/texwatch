# texwatch

[![CI](https://github.com/Arif-Foysal/texwatch/actions/workflows/ci.yml/badge.svg)](https://github.com/Arif-Foysal/texwatch/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/texwatch)](https://pypi.org/project/texwatch/)
[![Python](https://img.shields.io/pypi/pyversions/texwatch)](https://pypi.org/project/texwatch/)

**Your paper recompiles itself while you write.** Like Overleaf, but in your
terminal and your own editor.

Save a `.tex` file → the PDF is rebuilt about half a second later. That's it.

```bash
pipx install texwatch      # then:
texwatch paper.tex
```

---

## 60-second tour

**1. Start it on any `.tex` file:**

```bash
$ texwatch paper.tex

texwatch — watching /home/you/paper.tex
  engine    : pdflatex
  output    : /home/you/build
  deps      : 2 file(s) also watched
  debounce  : 500 ms
  revise    : off

Ctrl-C to stop.

watching for changes…
```

**2. Open `build/paper.pdf` in any PDF viewer** (once). Viewers that
auto-reload — Skim (macOS), Evince/Okular/Zathura (Linux), SumatraPDF
(Windows) — will show each rebuild live.

**3. Edit `paper.tex` (or any `\input` file) and save.** Half a second later:

```
✓ built /home/you/build/paper.pdf (2 passes, 1.1s)
```

**4. You made a mistake?** The PDF you had is kept, and you see *where*:

```
✗ compile failed
  ./paper.tex:19: Undefined control sequence.
  (keeping last successful PDF)
```

**5. Ctrl-C when done.** All build junk (`.aux`, `.log`, …) stays in
`build/`, out of your way.

---

## Example: revising a paper for resubmission (the killer feature)

Journals want a "marked-up copy" showing your changes: additions highlighted,
deletions struck through. Doing that by hand is miserable. texwatch does it
live, with one flag.

Say you're revising and the submitted version is frozen in
`submitted-v1.tex`:

```bash
$ texwatch paper.tex --revise submitted-v1.tex

texwatch — watching /home/you/paper.tex
  ...
  revise    : diffing against submitted-v1.tex (UNDERLINE)
```

Now **two PDFs** rebuild on every save:

| File | What it is |
|---|---|
| `build/paper.pdf` | your clean revised paper |
| `build/paper-diff.pdf` | **yellow highlight = added**, **red strikethrough = deleted** |

Edit as usual. Both PDFs stay in sync. When you're done: submit
`paper.pdf`, upload `paper-diff.pdf` as the marked-up copy. No manual
highlighting, ever.

> **Which file is which?** The file you're *editing* goes first; the *frozen
> original* goes after `--revise`. texwatch never modifies the original.

Works across `\input`/`\include` too — the diff is computed on the fully
expanded document (`latexdiff --flatten`), so editing `sections/intro.tex`
updates the diff PDF correctly.

Handy variants:

```bash
texwatch paper.tex --revise submitted-v1.tex --highlight classic  # latexdiff's native style
texwatch paper.tex --revise submitted-v1.tex --no-diff            # pause diffing, keep watching
texwatch paper.tex --revise submitted-v1.tex --diff-type CFONT    # other latexdiff markup
```

---

## Everyday recipes

```bash
# multi-file thesis: edits in any chapter rebuild the whole thing
texwatch thesis.tex

# keep build artifacts somewhere else
texwatch thesis.tex --out _build

# Xe/LuaLaTeX (fontspec, biblatex with biber output, etc.)
texwatch paper.tex --engine xelatex

# slower machine or huge doc? give compiles more room
texwatch paper.tex --timeout 120 --debounce 1000

# paper lives on a network drive / HPC cluster? inotify won't reach — poll instead
texwatch paper.tex --poll

# CI / scripts: compile once and exit
texwatch paper.tex --once

# start over
texwatch paper.tex --clean
```

---

## Installation

Requires **Python 3.9+** and any TeX distribution.

```bash
pipx install texwatch        # recommended (isolated, on PATH)
# or: uv tool install texwatch
# or: pip install --user texwatch
```

<details>
<summary><b>Don't have TeX installed yet?</b></summary>

| OS | Command |
|---|---|
| macOS | `brew install --cask mactex-no-gui` |
| Ubuntu/Debian | `sudo apt install texlive-latex-extra texlive-fonts-recommended` |
| Windows | [MiKTeX](https://miktex.org/download) |

texwatch finds TeX automatically — PATH first, then known locations
(`/Library/TeX/texbin` on macOS, `C:\texlive\*` and MiKTeX dirs on Windows,
`/usr/local/texlive/*` on Linux). Same for `latexdiff` (needed only for
revision mode).
</details>

---

## Command reference

```
texwatch REVISED.tex [--revise ORIGINAL.tex] [options]
```

### Revision mode
| Flag | Default | What it does |
|---|---|---|
| `--revise OLD.tex` | off | diff against this frozen baseline; also build `<name>-diff.pdf` |
| `--diff-type T` | `UNDERLINE` | latexdiff markup (`UNDERLINE`, `CFONT`, `CHANGEBAR`, `BOLD`, `PDFCOMMENT`…) |
| `--diff-out NAME` | `<stem>-diff` | basename for diff outputs |
| `--highlight STYLE` | `yellow` | `yellow` (highlighted) or `classic` (latexdiff native) |
| `--no-diff` | – | suspend diffing; clean PDF only |

### Build
| Flag | Default | What it does |
|---|---|---|
| `--engine E` | `pdflatex` | `pdflatex`, `xelatex`, or `lualatex` |
| `--out DIR` | `./build` | where PDFs and auxiliary files go |
| `--timeout S` | `30` | kill a hung compile after this many seconds |
| `--once` | – | compile once and exit |
| `--clean` | – | delete the build directory and exit |

### Watching
| Flag | Default | What it does |
|---|---|---|
| `--debounce MS` | `500` | quiet period after your last save before compiling |
| `--poll` | off | poll for changes (for NFS/SMB network mounts) |

### Output & diagnostics
| Flag | Default | What it does |
|---|---|---|
| `--quiet` | off | only show errors |
| `--verbose` | off | debug output on stderr |
| `--log-file FILE` | off | rotating debug log (attach to bug reports) |
| `--version`, `--help` | – | – |

---

## How it works, briefly

1. **You save** → texwatch sees the change but waits for **500 ms of quiet**
   (saves come in bursts; every keystroke-burst ends in one compile).
2. **One compile** runs (up to 3 passes so cross-references/citations settle).
   If you save *during* a compile, exactly one more runs afterwards — never a
   pile-up.
3. **Dependencies are watched too**: `\input`, `\include`,
   `\includegraphics`, `\bibliography`, `\lstinputlisting` — parsed and
   re-parsed after each build, so newly added files start being watched
   automatically.
4. **Revision mode** (if on): `latexdiff --flatten old.tex new.tex` produces
   the marked-up source, which is compiled right after the clean PDF. Diff
   failures never block the clean PDF — you always have a paper.
5. **Failures keep the last good PDF** and show the error with file and line
   number.

---

## Troubleshooting

| Symptom | Fix |
|---|---|
| `pdflatex not found` | Install TeX (see Installation) or add its `bin` dir to `PATH` |
| `another texwatch instance appears to be running` | Another watcher holds this build dir. Close it, or delete `build/.texwatch.lock` |
| Nothing happens when I save (network drive / HPC) | Use `--poll` — file events don't propagate over NFS/SMB |
| PDF in my viewer doesn't update | Use an auto-reloading viewer: Skim (macOS), Evince/Okular/Zathura (Linux), SumatraPDF (Windows). Acrobat/Edge lock the file on Windows |
| Diff PDF stops rebuilding, clean still works | latexdiff hiccuped. Read the warning; try `--no-diff` or another `--diff-type` |
| Weird characters in the diff | Save sources as UTF-8 (texwatch falls back to cp1252 automatically) |
| Need to report a bug | Run with `--verbose --log-file tw.log` and attach `tw.log` |

---

## For developers

```bash
git clone https://github.com/Arif-Foysal/texwatch && cd texwatch
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest              # unit + real-pdflatex integration tests
ruff check src tests
```

Releases: push a `vX.Y.Z` tag → CI runs the 3-OS × 5-Python matrix and
publishes to PyPI via trusted publishing.

## License

MIT
