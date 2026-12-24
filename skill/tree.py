"""The files of a skill folder and one digest over them, for whoever copies skills.

``skill.install`` recognises its own copies by this digest, and ``skill.layer`` tells by it
whether a core changed since a layer was rendered. Both leave out the noise a build leaves
out (:data:`skill.wheel.NEVER_SHIPPED_FILES`, :data:`skill.wheel.NEVER_SHIPPED_DIRS`).
"""

from __future__ import annotations

import hashlib
import os
from collections.abc import Mapping
from pathlib import Path

from skill.bundled import HISTORIES
from skill.wheel import NEVER_SHIPPED_DIRS, NEVER_SHIPPED_FILES


def tree_files(root: Path) -> dict[str, Path]:
    """``{relative path: path}`` of the files under ``root``, without the noise a build
    leaves out (``.DS_Store``, ``__pycache__``, ``.pyc``...) and without the install marker.
    Linked folders are not followed (a copy holds real folders where the source may
    hold links: such a copy is told apart by its marker, not by comparison)."""
    files = {}
    for folder, dirs, names in os.walk(root):
        dirs[:] = [d for d in dirs if d not in NEVER_SHIPPED_DIRS]
        for name in names:
            if name in NEVER_SHIPPED_FILES or name.endswith((".pyc", ".pyo")):
                continue
            if name in HISTORIES:  # a file in a submodule or a worktree
                continue
            path = Path(folder, name)
            files[path.relative_to(root).as_posix()] = path
    return files


def file_digest(path: Path) -> str:
    """The SHA-256 of a file's bytes, in hexadecimal."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def files_digest(files: Mapping[str, Path]) -> str:
    """One digest over files and their relative paths (:func:`tree_files` gives them)."""
    h = hashlib.sha256()
    for rel, path in sorted(files.items()):
        h.update(f"{rel}\0{file_digest(path)}\n".encode())
    return h.hexdigest()
