"""Bounded unified-diff reader. Preserve the new-file coordinates across hunks."""
from __future__ import annotations

from dataclasses import dataclass
import re

LIMIT = 240_000
MAX_FILES = 60
HEADER = re.compile(r"^@@ -(\d{1,9})(?:,(\d{1,9}))? \+(\d{1,9})(?:,(\d{1,9}))? @@")
LANGUAGES = {"py": "Python", "pyi": "Python", "js": "JavaScript", "jsx": "JavaScript",
             "mjs": "JavaScript", "ts": "TypeScript", "tsx": "TypeScript", "java": "Java"}


class ReviewError(ValueError):
    """An actionable error that is safe to display."""


@dataclass(frozen=True)
class Row:
    path: str
    kind: str
    line: int | None
    text: str
    hunk: int

    @property
    def language(self):
        return LANGUAGES.get(self.path.rsplit(".", 1)[-1].lower(), "Other")


def parse(text: str) -> tuple[list[Row], list[str]]:
    if len(text.encode()) > LIMIT:
        raise ReviewError("Diff exceeds 240 KB. Review a smaller change.")
    if "\x00" in text:
        raise ReviewError("Use a UTF-8 text diff.")
    rows, notes = [], []
    paths, seen = set(), set()
    path, hunk, new, old_left, new_left = "", 0, 0, 0, 0
    active = False

    def finish():
        if active and (old_left or new_left):
            raise ReviewError("Incomplete diff hunk. Include all context lines and check the @@ counts.")

    for raw in text.replace("\r\n", "\n").split("\n"):
        if raw.startswith("\\ No newline at end of file"):
            continue
        if raw.startswith("diff --git "):
            finish()
            path, active = "", False
            continue
        if raw.startswith("+++ ") and not (active and (old_left or new_left)):
            name = raw[4:].split("\t")[0].strip()
            if name.startswith('"') or len(name) > 400 or any(ord(c) < 32 for c in name):
                raise ReviewError("Use an unquoted UTF-8 file path of at most 400 characters.")
            path = name.removeprefix("b/")
            paths.add(path)
            if len(paths) > MAX_FILES:
                raise ReviewError(f"Limit a review to {MAX_FILES} changed files.")
            active = False
            continue
        match = HEADER.match(raw)
        if match:
            finish()
            if not path:
                raise ReviewError("Include a +++ b/filename header before each file's hunks.")
            old_left = int(match[2] or "1")
            new, new_left = int(match[3]), int(match[4] or "1")
            if new_left and new < 1:
                raise ReviewError("Invalid new-file line number.")
            hunk += 1
            active = True
            continue
        if raw.startswith(("Binary files ", "GIT binary patch")):
            notes.append("A binary change was skipped.")
        if not active:
            continue
        if not new_left and not old_left and (not raw or raw.startswith("--- ")):
            active = False
            continue
        if not raw or raw[0] not in " +-":
            raise ReviewError("Invalid hunk. Keep a leading space on unchanged lines.")
        marker = raw[0]
        if marker != "+":
            old_left -= 1
        if marker != "-":
            new_left -= 1
        if min(new_left, old_left) < 0:
            raise ReviewError("The number of changes does not match the @@ header.")
        if marker == "+":
            if (path, new) in seen:
                raise ReviewError("Overlapping changes. Provide a single diff for this revision.")
            seen.add((path, new))
        rows.append(Row(path, marker, new if marker != "-" else None, raw[1:], hunk))
        if len(rows) > 6000 or len(raw) > 5000:
            raise ReviewError("Use up to 6,000 diff lines with at most 4,999 characters each.")
        if marker != "-":
            new += 1
    finish()
    added = [r for r in rows if r.kind == "+"]
    if not added:
        raise ReviewError("No additions found. Include +++ file headers, @@ hunks and added lines.")
    others = {r.path for r in added if r.language == "Other"}
    if others:
        notes.append(f"{len(others)} file(s) have no built-in language checks. AI can still review them.")
    return rows, list(dict.fromkeys(notes))
