"""Parse a .tex file for \\input/\\include/graphics/bibliography dependencies."""

from __future__ import annotations

import re
from pathlib import Path

# Commands that pull in other files: (regex, default extension, kind)
_PATTERNS = [
    # \input{file} or \input file  (plain \input without braces)
    (
        re.compile(r"\\input\{([^}]+)\}|\\input\s+([^\s{%\\]+)"),
        ".tex",
        "tex",
    ),
    (re.compile(r"\\include\{([^}]+)\}"), ".tex", "tex"),
    (
        re.compile(
            r"\\includegraphics(?:\s*\[[^\]]*\])?\s*\{([^}]+)\}"
        ),
        "",
        "graphic",
    ),
    (re.compile(r"\\bibliography\{([^}]+)\}"), ".bib", "bib"),
    (re.compile(r"\\lstinputlisting(?:\s*\[[^\]]*\])?\s*\{([^}]+)\}"), "", "other"),
]

# TeX-style comment: everything after an unescaped %
_COMMENT = re.compile(r"(?<!\\)%.*")


def _strip_comments(text: str) -> str:
    return _COMMENT.sub("", text)


def _resolve(base_dir: Path, name: str, default_ext: str) -> Path | None:
    """Resolve a dependency path, trying with and without the default extension."""
    name = name.strip()
    if not name:
        return None
    candidate = Path(name)
    if not candidate.is_absolute():
        candidate = base_dir / candidate
    candidates = [candidate] if default_ext == "" else [candidate]
    if default_ext and candidate.suffix != default_ext:
        candidates.append(Path(str(candidate) + default_ext))
    for c in candidates:
        if c.is_file():
            try:
                return c.resolve()
            except OSError:
                return None
    return None


def parse_deps(
    tex_file: Path, _visited: set[Path] | None = None
) -> list[Path]:
    """Recursively find all files referenced by *tex_file* (cycle-safe).

    Returns resolved Paths, excluding *tex_file* itself.
    """
    if _visited is None:
        _visited = set()
    tex_file = tex_file.resolve()
    if tex_file in _visited:
        return []
    _visited.add(tex_file)

    try:
        # UTF-8 with fallback: Windows files are often cp1252/latin-1
        try:
            text = tex_file.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            text = tex_file.read_text(encoding="cp1252", errors="replace")
    except OSError:
        return []

    text = _strip_comments(text)
    base_dir = tex_file.parent
    deps: list[Path] = []

    for pattern, default_ext, kind in _PATTERNS:
        for match in pattern.finditer(text):
            raw = next((g for g in match.groups() if g), None)
            if raw is None:
                continue
            resolved = _resolve(base_dir, raw, default_ext)
            if resolved is None or resolved == tex_file:
                continue
            deps.append(resolved)
            if kind == "tex":
                deps.extend(parse_deps(resolved, _visited))

    # de-duplicate, preserve order
    seen: set[Path] = set()
    unique: list[Path] = []
    for d in deps:
        if d not in seen:
            seen.add(d)
            unique.append(d)
    return unique
