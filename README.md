# texwatch

[![CI](https://github.com/YOUR_USERNAME/texwatch/actions/workflows/ci.yml/badge.svg)](https://github.com/YOUR_USERNAME/texwatch/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/texwatch)](https://pypi.org/project/texwatch/)
[![Python](https://img.shields.io/pypi/pyversions/texwatch)](https://pypi.org/project/texwatch/)

**A terminal-based Overleaf for LaTeX.** Watch a `.tex` file, recompile
automatically when it changes, and keep the PDF refreshed — while you edit in
your own editor. On top of that, **revision mode** produces a journal-style
"marked-up copy" (yellow highlights for additions, red strikethrough for
deletions) that updates live as you revise a manuscript.

```text
$ texwatch manuscript/main.tex --revise manuscript/submitted-v1.tex

texwatch — watching manuscript/main.tex
  engine    : pdflatex
  output    : manuscript/build
  viewer    : Skim (auto-refresh) (pass --open to launch)
  deps      : 3 file(s) also watched
  debounce  : 500 ms
  revise    : diffing against submitted-v1.tex (UNDERLINE)
```

---

## Why texwatch?

- **Zero-config watch**: edit anywhere (VS Code, vim, TeXShop, Notepad++),
  texwatch rebuilds ~0.5 s after you save.
- **Dependency-aware**: edits to `\input`/`\include`/`\includegraphics`/
  `\bibliography` files also trigger rebuilds.
- **Revision mode**: an auto-regenerating highlighted "diff PDF" for
  journal resubmissions — no more manually marking changes.
- **Cross-platform**: macOS, Linux, Windows. Detects your TeX distribution and
  PDF viewer automatically.
- **Respectful of your machine**: debounced, queued compiles; artifacts in
  `build/`; your last good PDF is never destroyed by a broken compile.

---

## Install

Requires **Python 3.9+** and a TeX distribution (MacTeX / TeX Live / MiKTeX).

```bash
# any platform, isolated install (recommended)
pipx install texwatch
# or
uv tool install texwatch
# or
pip install --user texwatch
```

Install TeX if needed:

| OS | Command |
|---|---|
| macOS | `brew install --cask mactex-no-gui` |
| Debian/Ubuntu | `sudo apt install texlive-latex-extra texlive-fonts-recommended` |
| Windows | [MiKTeX](https://miktex.org/download) |

For **revision mode**, latexdiff is required (ships with full TeX Live/MacTeX;
MiKTeX may prompt to install it). On Windows we also recommend
[SumatraPDF](https://sumatrapdfproject.org/) for silent PDF refresh.

---

## Quick start

```bash
texwatch main.tex                     # watch & compile; open PDFs yourself
texwatch main.tex --open              # ...and launch the PDF viewer once
texwatch main.tex --revise v1.tex     # + live highlighted revision copy
```

Try the bundled demo:

```bash
git clone https://github.com/YOUR_USERNAME/texwatch && cd texwatch/examples
texwatch main.tex --revise v1.tex
# now edit main.tex or sections/intro.tex in another terminal and watch
# build/main.pdf and build/main-diff.pdf update
```

---

## The manual

### Concepts

```
texwatch REVISED.tex --revise REFERENCE.tex
```

| Argument | Role |
|---|---|
| `REVISED.tex` (positional) | The file you are editing. Watched and compiled. |
| `REFERENCE.tex` (`--revise`) | The frozen original (e.g. the submitted version). Used only as the "before" for latexdiff; never modified or compiled. |

Every time you save (in the revised file **or any of its dependencies**):

1. A **debounce** timer waits for 500 ms of quiet (resets on each save).
2. The clean PDF is compiled (up to 3 passes, resolving cross-references).
3. In revision mode, `latexdiff --flatten` computes the diff and the marked-up
   PDF is compiled right after. Diff failures never block the clean PDF.

### Revision mode

```bash
texwatch main.tex --revise submitted-v1.tex
```

produces:

| Output | Content |
|---|---|
| `build/main.pdf` | your clean revised paper |
| `build/main-diff.pdf` | changes marked: **yellow highlight = added**, **red strikethrough = deleted** (blue text inside math) |

Options:

```bash
--diff-type CFONT     # latexdiff markup style (UNDERLINE, CFONT, CHANGEBAR, BOLD…)
--diff-out mydiff     # custom output basename
--highlight classic   # latexdiff's native markup instead of yellow
--no-diff             # suspend diffing, keep watching (escape hatch)
```

Tips from the trenches:

- Keep the baseline file **frozen** — it's your reference snapshot.
- If a diff compile fails on exotic packages (algorithm2e, minted, …), use
  `--no-diff` to keep working, or try `--diff-type PDFCOMMENT`.
- Network drives (NFS/SMB, HPC home dirs) may not deliver file events:
  add `--poll`.

### All options

```text
Positional:
  tex                    the .tex file to watch

Build:
  --out DIR              build directory (default: ./build next to the tex file)
  --engine ENGINE        pdflatex | xelatex | lualatex (default: pdflatex)
  --timeout S            kill hung compiles after S seconds (default: 30)

Watching:
  --debounce MS          quiet period before compiling (default: 500)
  --poll                 use polling (for NFS/SMB/network mounts)
  --once                 compile once and exit
  --clean                remove the build directory and exit

Revision:
  --revise OLD.tex       enable revision mode against this baseline
  --diff-type T          latexdiff markup type (default: UNDERLINE)
  --diff-out NAME        basename for diff outputs (default: <stem>-diff)
  --highlight STYLE      yellow (default) or classic
  --no-diff              suspend diffing; clean PDF only

Output:
  --open                 launch the PDF viewer after the first build (default: off)
  --viewer CMD           custom viewer command; {pdf} placeholder
  --quiet                only show errors
  --verbose              debug output on stderr

Diagnostics:
  --log-file FILE        rotating debug log (attach to bug reports)
  --version, --help
```

### PDF viewers

| OS | Auto-refresh (preferred) | Fallback |
|---|---|---|
| macOS | Skim | Preview |
| Linux | Evince, Okular, Zathura, qpdfview | `xdg-open` |
| Windows | SumatraPDF | system default |

Override anytime: `--viewer 'open -a Skim {pdf}'`.
On Windows, Acrobat/Edge lock the PDF while open; texwatch therefore writes
compiles to the build dir and recommends SumatraPDF, which doesn't lock.

### Config discovery

texwatch finds TeX automatically: `PATH`, then known locations
(`/Library/TeX/texbin` on macOS; `C:\texlive\*\bin\windows` and MiKTeX dirs on
Windows; `/usr/local/texlive/*/bin/*` on Linux). Same for latexdiff.

---

## Troubleshooting

| Symptom | Fix |
|---|---|
| `pdflatex not found` | Install TeX (table above) or add its bin dir to PATH |
| `another texwatch instance appears to be running` | Another watcher holds the build dir. Close it, or delete `build/.texwatch.lock` |
| Nothing happens when I save on a network drive | Use `--poll` |
| Diff PDF doesn't rebuild but clean does | latexdiff hiccup — see the warning line; try `--no-diff` or another `--diff-type` |
| Windows: PDF doesn't refresh | Use SumatraPDF (Acrobat locks the file) |
| Weird characters in the diff | Ensure UTF-8 sources; texwatch falls back to cp1252 automatically |
| Something else broke | `texwatch ... --log-file tw.log --verbose` and attach `tw.log` to an issue |

---

## Development

```bash
git clone https://github.com/YOUR_USERNAME/texwatch && cd texwatch
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest          # 22 tests: unit + real-pdflatex integration
ruff check src tests
```

Releases: push a tag `v1.0.0` — CI builds the wheel/sdist and publishes to
PyPI via trusted publishing.

## License

MIT
