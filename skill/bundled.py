"""Link a package's bundled skills and agents into one or more Claude homes.

Packages that ship ``<pkg>/data/skills/<name>/`` (and ``<pkg>/data/agents/<name>.md``)
all need the same ~25 lines: link each into ``~/.claude/skills`` (or several Claude
homes, e.g. a second account's ``CLAUDE_CONFIG_DIR``), idempotently, reporting ``ok`` /
``install`` / ``conflict`` per asset and never overwriting something that is not ours
without ``force``. This is that mechanism, once.

**Pure standard library and self-contained on purpose**: a package that keeps zero
runtime dependencies can copy this file instead of depending on ``skill``.

>>> import tempfile, pathlib
>>> root = pathlib.Path(tempfile.mkdtemp())
>>> (root / "data/skills/demo").mkdir(parents=True)
>>> _ = (root / "data/skills/demo/SKILL.md").write_text("---\\nname: demo\\n---\\n")
>>> home = root / "home"
>>> [r["action"] for r in install_bundled(root / "data", homes=[home])]
['install']
>>> [r["action"] for r in install_bundled(root / "data", homes=[home])]
['ok']
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import stat
import uuid
import warnings
from collections.abc import Iterable, Sequence
from pathlib import Path

__all__ = ["claude_homes", "install_bundled", "install_counts"]

SKILLS_SUBDIR = "skills"
AGENTS_SUBDIR = "agents"

#: Left with each copy (inside a skill's folder, beside an agent's file as a dotted name):
#: what was installed, by which package, and its digest. A later run knows by it a copy of
#: its own that nobody edited. The same file ``skill.install`` writes; it holds no path.
MARKER = ".skill-install.json"
#: Left out when copies are compared: what running or browsing a skill leaves behind.
NOISE_FILES = frozenset({".DS_Store", "Thumbs.db", MARKER})
NOISE_DIRS = frozenset(
    {
        "__pycache__",
        ".git",
        ".pytest_cache",
        ".ruff_cache",
        ".mypy_cache",
        ".venv",
        ".tox",
        ".nox",
        ".hg",
    }
)
#: Runs of path parts that mark a throwaway install (``uvx``, ``uv run --with``,
#: ``pipx run``): a cache that is emptied one day, and every link into it with it.
_THROWAWAY = (
    ("archive-v0",),
    ("pipx", ".cache"),
    (".cache", "pipx"),
    ("Caches", "pipx"),
    ("pipx", "Cache"),
)


def claude_homes() -> list[Path]:
    """Every Claude Code home on this machine: ``~/.claude`` and ``~/.claude-*``.

    ``~/.claude`` counts whenever it exists (a fresh home has no ``skills`` folder yet,
    addaix/skill#37); another ``~/.claude-*`` folder counts when it has a ``skills``
    folder. ``CLAUDE_CONFIG_DIR``, when set, is included even if it has none yet.

    >>> all(isinstance(h, Path) for h in claude_homes())
    True
    """
    main = Path("~/.claude").expanduser()
    homes = [main] if main.is_dir() else []
    homes += [
        h for h in sorted(Path.home().glob(".claude-*")) if (h / SKILLS_SUBDIR).is_dir()
    ]
    configured = os.environ.get("CLAUDE_CONFIG_DIR")
    if configured and Path(configured).expanduser() not in homes:
        homes.append(Path(configured).expanduser())
    return homes


def _assets(source_dir: Path) -> list[tuple[Path, str]]:
    """``(source, path relative to a home)`` for every bundled skill (a folder with a
    ``SKILL.md``) and agent file."""
    skills, agents = source_dir / SKILLS_SUBDIR, source_dir / AGENTS_SUBDIR
    found = [
        (p, f"{SKILLS_SUBDIR}/{p.name}")
        for p in sorted(skills.iterdir() if skills.is_dir() else ())
        if os.path.isfile(p / "SKILL.md")
    ]
    found += [(p, f"{AGENTS_SUBDIR}/{p.name}") for p in sorted(agents.glob("*.md"))]
    return found


def _asset_name(src: Path) -> str:
    return src.stem if src.is_file() else src.name


def _digest(path: Path) -> str:
    """One digest over a file, or over a folder's files and their names, noise left out."""
    if path.is_file():
        return hashlib.sha256(path.read_bytes()).hexdigest()
    files = {}
    for folder, dirs, names in os.walk(path, followlinks=True):
        dirs[:] = [d for d in dirs if d not in NOISE_DIRS]
        for name in names:
            if name not in NOISE_FILES and not name.endswith((".pyc", ".pyo")):
                file = Path(folder, name)
                files[file.relative_to(path).as_posix()] = _digest(file)
    lines = "".join(f"{rel}\0{digest}\n" for rel, digest in sorted(files.items()))
    return hashlib.sha256(lines.encode()).hexdigest()


def _is_ours(dest: Path, src: Path) -> bool:
    """``dest`` already is a link to ``src`` (or a faithful copy of it)."""
    if dest.is_symlink():
        return (
            dest.resolve() == src.resolve()
        )  # (os.readlink can carry a \\?\ prefix on Windows)
    same_kind = (dest.is_file() and src.is_file()) or (dest.is_dir() and src.is_dir())
    return same_kind and _digest(dest) == _digest(src)


def _package_of(src: Path) -> str | None:
    """The import package that ships ``src`` in its ``data`` folder, if one does.

    >>> _package_of(Path("/nowhere/data/skills/demo")) is None
    True
    """
    data = src.parent.parent
    shipped = data.name == "data" and (data.parent / "__init__.py").is_file()
    return data.parent.name if shipped else None


def _marker_path(dest: Path) -> Path:
    return dest / MARKER if dest.is_dir() else dest.with_name(f".{dest.name}{MARKER}")


def _copied_state(dest: Path, src: Path) -> str:
    """``"ours"`` for a copy this function placed for the same asset and package and nobody
    edited since, ``"edited"`` for one changed since, else ``""``."""
    if dest.is_symlink() or not dest.exists():
        return ""
    try:
        marker = json.loads(_marker_path(dest).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ""
    if not isinstance(marker, dict):
        return ""
    placed = (marker.get("key"), marker.get("name"), marker.get("package"))
    if placed != (None, _asset_name(src), _package_of(src)):
        return ""
    return "ours" if marker.get("digest") == _digest(dest) else "edited"


def _mark(dest: Path, src: Path) -> None:
    """Leave at ``dest``, a copy just made of ``src``, the marker that says so."""
    if dest.is_dir():  # a copy keeps its source's modes, read-only ones included
        dest.chmod(dest.stat().st_mode | stat.S_IRWXU)
    marker = {
        "key": None,
        "name": _asset_name(src),
        "package": _package_of(src),
        "digest": _digest(dest),
    }
    _marker_path(dest).write_text(json.dumps(marker, indent=2) + "\n", "utf-8")


def _is_throwaway(path: Path) -> bool:
    """Whether ``path`` lies in the cache of a tool that runs packages without installing them.

    >>> _is_throwaway(Path("/home/me/.cache/uv/archive-v0/x1/lib/demo/data"))
    True
    """
    parts = path.parts
    return any(
        parts[i : i + len(mark)] == mark
        for mark in _THROWAWAY
        for i in range(len(parts) - len(mark) + 1)
    )


def _belongs_elsewhere(folder: Path, home: Path) -> str:
    """Whose tree a home's ``skills`` or ``agents`` ``folder`` really is, when it is a link.

    ``"package"``: a Python package's own ``data`` folder, where nothing is to be
    installed; ``"checkout"``: a git checkout that does not hold the home, where a real
    folder is somebody's source; ``""``: neither.
    """
    if not folder.is_symlink():
        return ""
    real = folder.resolve()
    if any(
        p.name == "data" and (p.parent / "__init__.py").is_file()
        for p in (real, *real.parents)
    ):
        return "package"
    root = next((p for p in (real, *real.parents) if (p / ".git").exists()), None)
    inside = (home.resolve(), *home.resolve().parents)
    return "checkout" if root is not None and root not in inside else ""


def _is_dangling(dest: Path) -> bool:
    """``dest`` is a link whose target is gone (say, a removed virtual environment's
    package data): it holds nothing, so replacing it loses nothing."""
    try:
        return dest.is_symlink() and not dest.exists()
    except OSError:  # unreadable: not known to be dangling
        return False


def _remove(dest: Path) -> None:
    if dest.is_symlink() or dest.is_file():
        dest.unlink()
        return
    for folder, _, names in os.walk(dest):  # read-only content is removed too
        os.chmod(folder, stat.S_IRWXU)
        for file in (Path(folder, name) for name in names):
            if not file.is_symlink():
                os.chmod(file, stat.S_IRUSR | stat.S_IWUSR)
    shutil.rmtree(dest)


def _build(src: Path, dest: Path, *, link: bool) -> str:
    """Link ``src`` at the free path ``dest`` (a copy where symlinks are unavailable, or
    when ``link`` is false). Returns the method."""
    if link:
        try:
            os.symlink(src, dest, target_is_directory=src.is_dir())
            return "symlink"
        except (OSError, NotImplementedError):
            pass
    if src.is_dir():
        shutil.copytree(src, dest)
    else:
        shutil.copy2(src, dest)
    return "copy"


def _place(src: Path, dest: Path, *, link: bool = True) -> str:
    """Put ``src`` at ``dest``, as :func:`_build` does. It is built beside ``dest`` and
    swapped in, so that a failure leaves what was there. Returns the method."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    tag = uuid.uuid4().hex[:8]
    fresh = dest.with_name(f".{dest.name}.skill-new-{tag}")
    old = dest.with_name(f".{dest.name}.skill-old-{tag}")
    try:
        method = _build(src, fresh, link=link)
        if method == "copy" and src.is_dir():
            _mark(fresh, src)
        replaced = dest.exists() or dest.is_symlink()
        if replaced:
            os.rename(dest, old)
        try:
            os.rename(fresh, dest)
        except BaseException:
            if replaced:
                os.rename(old, dest)
            raise
    except BaseException:
        if fresh.exists() or fresh.is_symlink():
            _remove(fresh)
        raise
    if replaced:
        _remove(old)
    if src.is_file():  # its marker stands beside it
        if method == "copy":
            _mark(dest, src)
        else:
            _marker_path(dest).unlink(missing_ok=True)
    return method


def _found(dest: Path, *, ours: bool) -> str:
    """What is at ``dest`` before anything is placed: ``""`` (nothing), ``"link"`` (a
    symlink, to the source or elsewhere, dangling included), ``"copy"`` (a faithful copy
    of the source) or ``"other"`` (a different file or folder) (addaix/skill#51)."""
    if dest.is_symlink():
        return "link"
    if not dest.exists():
        return ""
    return "copy" if ours else "other"


def install_bundled(
    source_dir: str | Path,
    *,
    homes: Iterable[str | Path] | None = None,
    force: bool = False,
    dry_run: bool = False,
    only: Sequence[str] | None = None,
    copy: bool = False,
) -> list[dict]:
    """Install a package's bundled skills and agents into each Claude home.

    ``source_dir`` holds ``skills/<name>/`` directories and/or ``agents/<name>.md`` files
    (a package's ``data`` folder). ``homes`` defaults to :func:`claude_homes`. ``only``
    names the assets to install (default: all); an unknown name raises ``ValueError``.
    ``copy`` places copies instead of links (a link is the default, so upgrading the
    package upgrades the skill; a copy is also what happens where symlinks fail, and when
    the package runs from a throwaway install, such as ``uvx``, whose files go away).
    A copy placed here is replaced when the package's skill changed, without ``force``,
    as long as nobody edited it.
    Returns one row per (home, asset) with these keys:

    - ``home``, ``name``: where and which asset;
    - ``kind``: ``"skill"`` or ``"agent"``;
    - ``source``: the path the asset is installed from;
    - ``destination``: the path it is (or would be) installed to;
    - ``found``: what was at ``destination`` before: ``""`` (nothing), ``"link"`` (a
      symlink, to the source or elsewhere), ``"copy"`` (a faithful copy of the source)
      or ``"other"`` (different content), so a caller can say *which* conflict it is;
    - ``action``: one of

      - ``"ok"``: already installed (a link to the source, or an identical copy);
      - ``"install"``: installed now (or would be, under ``dry_run``);
      - ``"conflict"``: something else is at that name; left alone unless ``force``.
        A dangling link at that name (its target gone) is not a conflict: it is replaced.
        Also what ``force`` does not change: a home whose ``skills`` or ``agents`` is a
        link into a Python package's own data folder, or into another git checkout where
        a real file or folder has that name;
      - ``"error"``: it could not be looked at or placed; ``reason`` says why, a warning
        is given, and the other assets go on.

    - ``method``: ``"symlink"`` or ``"copy"``; empty when nothing was placed (``ok``,
      ``conflict``, ``dry_run``);
    - ``reason``: a short phrase: ``not present``, ``already linked``, ``replacing``
      (something was there and is replaced), ``identical copy``, ``something else there``,
      ``edited since it was installed``, or a sentence for the rarer cases above.

    ``source_dir`` may be relative: it is resolved first, so links point at the real
    source whatever the current directory is later.

    >>> install_bundled("/no/such/folder", homes=["/tmp/never-used"])
    []
    """
    source_dir = Path(source_dir).expanduser().resolve()
    homes = [
        Path(h).expanduser() for h in (homes if homes is not None else claude_homes())
    ]
    assets = [(src, rel, _asset_name(src)) for src, rel in _assets(source_dir)]
    if only is not None:
        wanted = [only] if isinstance(only, str) else list(only)
        known = {name for _, _, name in assets}
        unknown = [n for n in wanted if n not in known]
        if unknown:
            raise ValueError(
                f"no bundled asset named {', '.join(map(repr, unknown))}; "
                f"available: {sorted(known)}"
            )
        assets = [a for a in assets if a[2] in set(wanted)]
    link = not copy and not _is_throwaway(source_dir)
    rows: list[dict] = []
    for home in homes:
        for src, rel, name in assets:
            dest = home / rel
            row = {
                "home": str(home),
                "name": name,
                "kind": "skill" if src.is_dir() else "agent",
                "action": "error",
                "source": str(src),
                "destination": str(dest),
                "found": "",
                "method": "",
                "reason": "",
            }
            try:
                ours = _is_ours(dest, src)
                row["found"] = _found(dest, ours=ours)
                action, row["reason"] = _verdict(
                    src, dest, home=home, ours=ours, force=force
                )
                if action == "install" and not dry_run:
                    row["method"] = _place(src, dest, link=link)
                row["action"] = action
            except OSError as error:
                row["reason"] = str(error)
                warnings.warn(f"{name} not installed at {dest}: {error}", stacklevel=2)
            rows.append(row)
    return rows


def _verdict(
    src: Path, dest: Path, *, home: Path, ours: bool, force: bool
) -> tuple[str, str]:
    """``(action, reason)`` for one asset, before anything is placed."""
    if ours:
        return "ok", "already linked" if dest.is_symlink() else "identical copy"
    elsewhere = _belongs_elsewhere(dest.parent, home)
    if elsewhere == "package":
        return "conflict", f"{dest.parent} is a link into a package's own folder"
    if not (dest.exists() or dest.is_symlink()):
        return "install", "not present"
    copied = _copied_state(dest, src)
    if elsewhere == "checkout" and not dest.is_symlink() and copied != "ours":
        return (
            "conflict",
            f"{dest.parent} is a link into a git checkout that has its own",
        )
    if force or copied == "ours" or _is_dangling(dest):
        return "install", "replacing"
    if copied == "edited":
        return "conflict", "edited since it was installed"
    return "conflict", "something else there"


def install_counts(rows: Iterable[dict]) -> dict[str, int]:
    """Totals of :func:`install_bundled` rows by action, always with these three keys
    (and ``error`` when there is one).

    >>> install_counts([{"action": "ok"}, {"action": "install"}, {"action": "ok"}])
    {'install': 1, 'ok': 2, 'conflict': 0}
    """
    counts = {"install": 0, "ok": 0, "conflict": 0}
    for row in rows:
        counts[row["action"]] = counts.get(row["action"], 0) + 1
    return counts
