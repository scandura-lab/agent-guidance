"""Check stamped copies of agent-guidance pages, using only the copies themselves.

What it does: for each file in a folder, reads its stamp line, hashes the text below the stamp,
and reports INTACT when that hash equals the sha256 the stamp carries, EDITED IN PLACE when it
does not, and NO STAMP for a file without a stamp line in the one form `Stamp` writes.
Where it fits: `tools/stamp.py` writes this file, stamped, into every project folder it stamps,
so a project's own test can run it with no clone of agent-guidance and no network:
`python3 <folder>/copy_check.py <folder>` exits 0 only when every file in the folder is INTACT.
The folder holds the copies and nothing else. This module reads; it never writes. `Stamp` is the
one stamp object: `Stamp.line` writes the one form and `Stamp.parse` reads only that form, and
`tools/stamp.py` uses both, so the stamp has one owner.
"""
from __future__ import annotations

import hashlib
import re
import sys
from dataclasses import dataclass
from pathlib import Path

_TAIL = "Do not edit here; propose changes to that repository."
_FORM = re.compile(
    r"^(?:# )?Copied from agent-guidance (?P<page>\S+) at (?P<sha>[0-9a-f]{12}) "
    r"\((?P<date>\d{4}-\d{2}-\d{2}); sha256 (?P<digest>[0-9a-f]{64})\)\. " + re.escape(_TAIL) + "$"
)


def body_digest(body: str) -> str:
    """The sha256 a stamp carries: of the copied text below the stamp line and its blank line."""
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class Stamp:
    """The stamp a copy carries: its source page, the commit, that commit's date, the body's sha256."""

    page: str
    sha: str
    date: str
    digest: str

    @classmethod
    def of(cls, page: str, sha: str, date: str, body: str) -> Stamp:
        """The stamp for <body>, copied from <page> at commit <sha> of <date>."""
        return cls(page, sha[:12], date, body_digest(body))

    @classmethod
    def parse(cls, line: str) -> Stamp | None:
        """The stamp <line> states, or None when <line> is not a stamp in the one form `line` writes."""
        m = _FORM.match(line)
        return cls(m["page"], m["sha"], m["date"], m["digest"]) if m else None

    def line(self, *, comment: bool = False) -> str:
        """The one stamp line; `comment` prefixes '# ' (for a copied .py file)."""
        text = f"Copied from agent-guidance {self.page} at {self.sha} ({self.date}; sha256 {self.digest}). {_TAIL}"
        return f"# {text}" if comment else text


def split_copy(text: str) -> tuple[list[str], Stamp | None, str]:
    """(project header lines, the stamp, body below the stamp and its blank line)."""
    lines = text.split("\n")
    for i, line in enumerate(lines):
        stamp = Stamp.parse(line)
        if stamp is not None:
            rest = lines[i + 1 :]
            if rest and rest[0] == "":
                rest = rest[1:]
            return lines[:i], stamp, "\n".join(rest)
    return [], None, text


@dataclass(frozen=True)
class CopyCheck:
    """One file's result: its path, its state (INTACT, EDITED IN PLACE, NO STAMP), its source page."""

    path: Path
    state: str
    page: str | None


def check_copy(path: Path) -> CopyCheck:
    _, stamp, body = split_copy(path.read_text(encoding="utf-8"))
    if stamp is None:
        return CopyCheck(path, "NO STAMP", None)
    state = "INTACT" if body_digest(body) == stamp.digest else "EDITED IN PLACE"
    return CopyCheck(path, state, stamp.page)


def check_folder(folder: Path) -> list[CopyCheck]:
    """One result per file in <folder>, hidden files and subfolders aside; refuses an empty folder."""
    files = sorted(p for p in Path(folder).iterdir() if p.is_file() and not p.name.startswith("."))
    if not files:
        raise ValueError(f"{folder} holds no files to check")
    return [check_copy(p) for p in files]


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print("usage: python3 copy_check.py FOLDER", file=sys.stderr)
        return 1
    results = check_folder(Path(argv[0]))
    for r in results:
        print(f"{r.state} {r.path}" + (f" (from {r.page})" if r.page else ""))
    return 0 if all(r.state == "INTACT" for r in results) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
