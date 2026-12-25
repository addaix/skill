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

:func:`uninstall_bundled` is the way back:

>>> [r["action"] for r in uninstall_bundled(root / "data", homes=[home])]
['remove']
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import stat
import uuid
import warnings
from collections.abc import Callable, Iterable, Sequence
from pathlib import Path

__all__ = ["claude_homes", "install_bundled", "install_counts", "uninstall_bundled"]

SKILLS_SUBDIR = "skills"
AGENTS_SUBDIR = "agents"

#: Left with each copy (inside a skill's folder, beside an agent's file as a dotted name):
#: what was installed, by which package, and its digest. A later run knows by it a copy of
#: its own that nobody edited. The same file ``skill.install`` writes; it holds no path.
MARKER = ".skill-install.json"
#: Left out when copies are compared: what running or browsing a skill leaves behind. (A
#: ``.git`` in a copy is not that: somebody keeps a history there, see ``_has_additions``.)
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
#: What makes a folder a repository: never copied, and an addition where a copy has it.
HISTORIES = (".git", ".hg")
#: Folders of a package that hold its skills; never the package itself.
DATA_DIRS = {"data", "skills", "_skills", "agents"}
#: Runs of path parts that mark a throwaway install (``uvx``, ``uv run --with``,
#: ``pipx run``): a cache that is emptied one day, and every link into it with it.
_THROWAWAY = (
    ("archive-v0",),
    ("environments-v2",),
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


def _asset_name(path: Path) -> str:
    """The name of the asset at ``path``, in a package or in a home, there or not."""
    return path.stem if path.parent.name == AGENTS_SUBDIR else path.name


def _is_asset(src: Path) -> bool:
    """Whether the package still ships ``src``; so it is taken to where that cannot be
    known (closed, a disk that fails, or a broken link in the source)."""
    try:
        file = src if src.parent.name == AGENTS_SUBDIR else src / "SKILL.md"
        return stat.S_ISREG(file.stat().st_mode)
    except (FileNotFoundError, NotADirectoryError):
        return _is_link(src)
    except (OSError, ValueError):
        return True


def _is_gone(path: Path) -> bool:
    """Whether ``path`` leads to nothing. False where that cannot be known, which
    ``Path.exists`` does not tell apart in every version of Python."""
    try:
        path.stat()
    except (FileNotFoundError, NotADirectoryError):
        return True
    except (OSError, ValueError):
        pass
    return False


def _is_link(path: Path) -> bool:
    """A symlink, or a Windows directory junction (which ``is_symlink`` misses)."""
    return path.is_symlink() or bool(
        getattr(os.path, "isjunction", None) and os.path.isjunction(path)
    )


def _left_out(folder: str | Path, names: Iterable[str]) -> set[str]:
    """Which entries of ``folder`` are neither compared nor copied: noise, and a link to
    the folder itself or to one above it, which has no end."""
    here = os.path.realpath(folder)
    return {
        name
        for name in names
        if name in NOISE_FILES
        or name in NOISE_DIRS
        or name.endswith((".pyc", ".pyo"))
        or (
            _is_link(path := Path(folder, name))
            and f"{here}{os.sep}".startswith(f"{os.path.realpath(path)}{os.sep}")
        )
    }


def _digest(path: Path, *, follow: bool = False) -> str:
    """One digest over a file, or over a folder's files and their names, noise left out.

    ``follow`` reads the folders that a package's own source links to, since a copy of it
    holds their files; elsewhere such a link counts as an entry and is not entered. So
    does a folder that cannot be read.
    """
    if path.is_file():
        return hashlib.sha256(path.read_bytes()).hexdigest()
    files = {}

    def closed(error: OSError) -> None:
        files[Path(error.filename).relative_to(path).as_posix()] = "closed"

    for folder, dirs, names in os.walk(path, followlinks=follow, onerror=closed):
        linked = [] if follow else [d for d in dirs if _is_link(Path(folder, d))]
        dirs[:] = set(dirs) - _left_out(folder, dirs)
        for name in {*names, *linked} - _left_out(folder, [*names, *linked]):
            file = Path(folder, name)
            rel = file.relative_to(path).as_posix()
            files[rel] = "link" if name in linked else _digest(file)
    lines = "".join(f"{rel}\0{digest}\n" for rel, digest in sorted(files.items()))
    return hashlib.sha256(lines.encode("utf-8", "surrogateescape")).hexdigest()


def _is_ours(dest: Path, src: Path) -> bool:
    """``dest`` already is a link to ``src`` (or a faithful copy of it)."""
    if _is_link(dest):  # (os.readlink can carry a \\?\ prefix on Windows)
        return dest.resolve() == src.resolve()
    same_kind = (dest.is_file() and src.is_file()) or (dest.is_dir() and src.is_dir())
    return same_kind and _digest(dest) == _digest(src, follow=True)


def _package_folder(src: Path) -> Path | None:
    for folder in src.parents[:3]:
        if folder.name not in DATA_DIRS and (folder / "__init__.py").is_file():
            return folder
    return None


def _package_of(src: Path) -> str | None:
    """The name of the import package that ships ``src`` (``<package>/data/skills/<name>``
    and the like), None for a source outside any: the nearest of the three folders above
    it that has an ``__init__.py`` and is not itself a folder of data.

    >>> _package_of(Path("/nowhere/data/skills/demo")) is None
    True
    """
    folder = _package_folder(src)
    return folder and folder.name


def _root_of(src: Path) -> str | None:
    """Which folder of which package holds ``src``, from the top-level package on, such as
    ``demo/data`` or ``demo/assets``: two packages may each have a part named ``assets``.
    None for a source outside any package."""
    top = _package_folder(src)
    if top is None:
        return None
    while top != top.parent and (top.parent / "__init__.py").is_file():
        top = top.parent
    return src.parents[1].relative_to(top.parent).as_posix()


def _marker_path(dest: Path) -> Path:
    return dest / MARKER if dest.is_dir() else dest.with_name(f".{dest.name}{MARKER}")


def _read_marker(dest: Path) -> dict:
    try:
        marker = json.loads(_marker_path(dest).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return marker if isinstance(marker, dict) else {}


def _has_additions(dest: Path, src: Path) -> bool:
    """Whether the copy ``dest`` holds, at any depth, what a comparison of files does not
    see: a history (:data:`HISTORIES`, which no installer copies), a linked folder that
    ``src`` has not, or a folder that cannot be read."""
    if not dest.is_dir():
        return False
    closed: list[OSError] = []
    for folder, dirs, names in os.walk(dest, onerror=closed.append):
        for name in [*dirs, *names]:
            path = Path(folder, name)
            if name in HISTORIES:
                return True
            if name in dirs and _is_link(path):
                if not os.path.lexists(src / path.relative_to(dest)):
                    return True
        dirs[:] = [d for d in dirs if d not in NOISE_DIRS]
    return bool(closed)


def _copied_state(dest: Path, src: Path, *, package: str | None = None) -> str:
    """``"ours"`` for a copy placed here for the same asset and package and not edited
    since, ``"edited"`` for one changed since, else ``""``. A source outside any package
    has nothing to know its copies by; ``package`` names the one of a source that is gone."""
    package = package or _package_of(src)
    if package is None or _is_link(dest) or not dest.exists():
        return ""
    marker = _read_marker(dest)
    placed = (marker.get("key"), marker.get("name"), marker.get("package"))
    if placed != (None, _asset_name(src), package):
        return ""
    unedited = marker.get("digest") == _digest(dest) and not _has_additions(dest, src)
    return "ours" if unedited else "edited"


def _mark(dest: Path, src: Path) -> None:
    """Leave at ``dest``, a copy just made of ``src``, the marker that says so."""
    if dest.is_dir():  # a copy keeps its source's modes, read-only ones included
        dest.chmod(dest.stat().st_mode | stat.S_IRWXU)
    marker = {
        "key": None,
        "name": _asset_name(src),
        "package": _package_of(src),
        "root": _root_of(src),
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
    if not _is_link(folder):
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


def _holds(a: Path, b: Path) -> bool:
    """Whether one of two existing paths is, or lies in, the other, however they are
    spelled (some file systems ignore case)."""
    a, b = a.resolve(), b.resolve()
    return any(os.path.samefile(a, p) for p in (b, *b.parents)) or any(
        os.path.samefile(b, p) for p in a.parents
    )


def _is_dangling(dest: Path) -> bool:
    """``dest`` is a link whose target is gone (say, a removed virtual environment's
    package data): it holds nothing, so replacing it loses nothing."""
    try:
        return _is_link(dest) and not dest.exists()
    except OSError:  # unreadable: not known to be dangling
        return False


def _is_stale(dest: Path, src: Path) -> bool:
    """``dest`` is a link to the same asset of the same package in a throwaway install."""
    if not _is_link(dest) or not _is_throwaway(real := dest.resolve()):
        return False
    package = _package_of(src)
    return package is not None and (package, src.name) == (_package_of(real), real.name)


def _remove(dest: Path) -> None:
    """Remove a file, a link (never what it leads to) or a folder, read-only ones too."""
    if _is_link(dest):
        try:
            dest.unlink()
        except OSError:
            os.rmdir(dest)  # a junction on Windows
        return
    windows = os.name == "nt"  # where a read-only file cannot be removed; elsewhere its
    if dest.is_file():  # folder decides, and a mode is shared with every hard link
        if windows:
            dest.chmod(stat.S_IWRITE)
        dest.unlink()
        return
    for folder, dirs, names in os.walk(dest):
        dirs[:] = [d for d in dirs if not _is_link(Path(folder, d))]
        os.chmod(folder, stat.S_IRWXU)
        for file in (Path(folder, name) for name in names if windows):
            if not file.is_symlink():
                file.chmod(stat.S_IWRITE)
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
        shutil.copytree(src, dest, ignore=_left_out)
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
        replaced = dest.exists() or _is_link(dest)
        if replaced:
            os.rename(dest, old)
        try:
            os.rename(fresh, dest)
        except BaseException:
            if not _is_ours(dest, src):  # (another process may have placed it just now)
                if replaced:
                    _put_back(old, dest)
                raise
            _remove(fresh)
    except BaseException:
        if fresh.exists() or _is_link(fresh):
            _remove(fresh)
        raise
    # In place: what fails from here on is no failure to install.
    if src.is_file():  # its marker stands beside it
        if method == "copy":
            _tidy(_mark, dest, src)
        else:
            _tidy(lambda path: path.unlink(missing_ok=True), _marker_path(dest))
    if replaced:
        _tidy(_remove, old)
    return method


def _put_back(old: Path, dest: Path) -> None:
    try:
        os.rename(old, dest)
    except OSError as error:
        raise OSError(f"what was at {dest} is now at {old}: {error}") from error


def _tidy(action: Callable, path: Path, *args) -> None:
    """Do ``action`` on ``path``; a failure is a warning."""
    try:
        action(path, *args)
    except OSError as error:
        warnings.warn(f"done, but {path} was left behind: {error}", stacklevel=4)


def _found(dest: Path, *, ours: bool) -> str:
    """What is at ``dest`` before anything is placed: ``""`` (nothing), ``"link"`` (a
    symlink, to the source or elsewhere, dangling included), ``"copy"`` (a faithful copy
    of the source) or ``"other"`` (a different file or folder) (addaix/skill#51)."""
    if _is_link(dest):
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
    orphans: bool = False,
) -> list[dict]:
    """Install a package's bundled skills and agents into each Claude home.

    ``source_dir`` holds ``skills/<name>/`` directories and/or ``agents/<name>.md`` files
    (a package's ``data`` folder). ``homes`` defaults to :func:`claude_homes`. ``only``
    names the assets to install (default: all); an unknown name raises ``ValueError``.
    ``copy`` places copies instead of links (a link is the default, so upgrading the
    package upgrades the skill; a copy is also what happens where symlinks fail, and when
    the package runs from a throwaway install, such as ``uvx``, whose files go away).
    A copy placed here is replaced when the package's skill changed, without ``force``,
    as long as nobody edited it. ``orphans`` adds a row for each asset placed here that the
    package no longer ships (dropped or renamed), whatever ``only`` says;
    :func:`uninstall_bundled` removes them, except those edited since.
    Returns one row per (home, asset) with these keys:

    - ``home``, ``name``: where and which asset;
    - ``kind``: ``"skill"`` or ``"agent"``;
    - ``source``: the path the asset is installed from;
    - ``destination``: the path it is (or would be) installed to;
    - ``found``: what was at ``destination`` before: ``""`` (nothing), ``"link"`` (a
      symlink, to the source or elsewhere), ``"copy"`` (a faithful copy of the source)
      or ``"other"`` (different content), so a caller can say *which* conflict it is;
    - ``action``: one of

      - ``"ok"``: already installed (a link to the source, or an identical copy; where a
        copy is to be placed, a link is replaced by one);
      - ``"install"``: installed now (or would be, under ``dry_run``);
      - ``"conflict"``: something else is at that name; left alone unless ``force``.
        A dangling link at that name (its target gone) is not a conflict: it is replaced.
        Also what ``force`` does not change: a folder that holds the package itself, and
        a home whose ``skills`` or ``agents`` is a link into a Python package's own data
        folder, or into another git checkout where a real file or folder has that name;
      - ``"orphan"``: only with ``orphans``: placed for an asset that is no longer there;
        ``reason`` is ``no longer shipped``, or why :func:`uninstall_bundled` leaves it;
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
    if orphans:
        _check_source(source_dir)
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
            row = _row(home, src, dest)
            try:
                ours = _is_ours(dest, src)
                row["found"] = _found(dest, ours=ours)
                action, row["reason"] = _verdict(
                    src, dest, home=home, ours=ours, force=force, link=link
                )
                if action == "install" and not dry_run:
                    row["method"] = _place(src, dest, link=link)
                row["action"] = action
            except (OSError, RuntimeError, ValueError) as error:  # (a loop of links)
                row["reason"] = str(error)
                warnings.warn(f"{name} not installed at {dest}: {error}", stacklevel=2)
            rows.append(row)
    if orphans:
        gone = uninstall_bundled(source_dir, homes=homes, orphans=True, dry_run=True)
        rows += [
            row if row["action"] == "error" else {**row, "action": "orphan"}
            for row in gone
        ]
    return rows


def _row(home: Path, src: Path, dest: Path) -> dict:
    """A row about ``dest``, before anything is known of it."""
    return {
        "home": str(home),
        "name": _asset_name(dest),
        "kind": "agent" if dest.parent.name == AGENTS_SUBDIR else "skill",
        "action": "error",
        "source": str(src),
        "destination": str(dest),
        "found": "",
        "method": "",
        "reason": "",
    }


def _verdict(
    src: Path, dest: Path, *, home: Path, ours: bool, force: bool, link: bool
) -> tuple[str, str]:
    """``(action, reason)`` for one asset, before anything is placed."""
    if ours and (link or not _is_link(dest)):
        return "ok", "already linked" if _is_link(dest) else "identical copy"
    elsewhere = _belongs_elsewhere(dest.parent, home)
    if elsewhere == "package":
        return "conflict", f"{dest.parent} is a link into a package's own folder"
    if not (dest.exists() or _is_link(dest)):
        return "install", "not present"
    if not _is_link(dest) and _holds(dest, src):
        return "conflict", "the package itself is there"
    copied = _copied_state(dest, src)
    if elsewhere == "checkout" and not _is_link(dest) and copied != "ours":
        where = f"{dest.parent} is a link into a git checkout that has its own"
        return "conflict", f"{where}; remove that one by hand if it may go"
    if force or ours or copied == "ours" or _is_dangling(dest) or _is_stale(dest, src):
        return "install", "replacing"
    if copied == "edited":
        return "conflict", "edited since it was installed"
    return "conflict", "something else there"


def _check_source(source_dir: Path) -> None:
    """Raise unless what ``source_dir`` ships can be known: of a mistyped folder, or a
    closed one, every asset would seem to be dropped."""
    folders = [source_dir / subdir for subdir in (SKILLS_SUBDIR, AGENTS_SUBDIR)]
    folders = [f for f in folders if _is_link(f) or not _is_gone(f)]
    if not folders or not all(folder.is_dir() for folder in folders):
        raise ValueError(
            f"{source_dir} has no {SKILLS_SUBDIR!r} or {AGENTS_SUBDIR!r} folder, so what "
            "is no longer shipped is not known"
        )
    for folder in folders:
        os.listdir(folder)


def _without_prefix(said: str) -> str:
    """What a link says, without what Windows puts before a long path."""
    if said.startswith("\\\\?\\UNC\\"):  # a network share
        return "\\\\" + said[8:]
    return said.removeprefix("\\\\?\\")


def _is_link_of(dest: Path, src: Path, package: str | None) -> bool:
    """Whether the link ``dest`` was placed for ``src``, be ``src`` there or gone.

    What counts is what the link says, not where it leads in the end: a link that goes
    through another one, or a relative one, was made by somebody else. A link to the same
    asset of the same package elsewhere counts when that install is gone (a removed
    environment) or a throwaway one.
    """
    target = Path(_without_prefix(os.readlink(dest)))
    if not target.is_absolute():
        return False
    try:
        real = target.parent.resolve() / target.name
        if real == src.parent.resolve() / src.name:
            if _is_asset(src) or _is_gone(src):
                return True
            left = os.listdir(src)  # no skill, but maybe a folder that skills share
            return not set(left) - _left_out(src, left)
        if (real.parent.name, real.name) != (src.parent.name, src.name):
            return False
        if root := _root_of(src):
            known = real.parents[1].as_posix().endswith(f"/{root}")
        else:
            known = package in {p.name for p in real.parents[:3]} - DATA_DIRS
        return known and (_is_throwaway(real) or _is_gone(dest))
    except (OSError, RuntimeError):  # a loop, or closed: somebody else's
        return False


def _placed_state(dest: Path, src: Path, package: str | None) -> str:
    """``"ours"`` for a link or an unedited copy placed for ``src``, ``"edited"`` for a
    copy changed since, ``"unknown"`` for a copy that may be ours, but its marker does not
    tell: it was made from a source outside any package, as ``src`` is, or by an earlier
    version, which noted less, of an asset that is not there any more. Else ``""``."""
    if _is_link(dest):
        return "ours" if _is_link_of(dest, src, package) else ""
    state, root = _copied_state(dest, src, package=package), _root_of(src)
    marker = _read_marker(dest)
    noted = str(marker.get("root") or "")
    if state and noted:
        here = src.parents[1].as_posix()
        if here.endswith(f"/{noted}"):
            return state
        if root is None or Path(noted).parts[0] != Path(root).parts[0]:
            return ""
        # placed from another folder of the package, which may ship it still
        there = Path(here.removesuffix(root), noted, src.parent.name, src.name)
        return "" if _is_asset(there) else state
    if state:
        return state if root is None or _is_asset(src) else "unknown"
    placed = [marker.get(k, "") for k in ("key", "name", "package")]
    ours_maybe = root is None and placed == [None, _asset_name(src), None]
    return "unknown" if ours_maybe else ""


def _entries(folder: Path, home: Path, source: Path) -> list[Path]:
    """What may be an asset in ``folder`` (``home``'s ``skills`` or ``agents``); nothing
    where that is ``source`` itself, or another package's own folder."""
    try:
        names = os.listdir(folder)
    except (FileNotFoundError, NotADirectoryError):
        return []
    if source.exists() and os.path.samefile(folder, source):
        return []
    if _belongs_elsewhere(folder, home) == "package":
        return []
    suffix = ".md" if folder.name == AGENTS_SUBDIR else ""
    return [folder / name for name in sorted(names) if name.endswith(suffix)]


def _take_away(dest: Path) -> None:
    """Remove a link or a copy placed here. A copy goes from its name at once, so that a
    failure half way leaves no half of it there."""
    if _is_link(dest):
        _remove(dest)
        return
    marker = _marker_path(dest)
    old = dest.with_name(f".{dest.name}.skill-old-{uuid.uuid4().hex[:8]}")
    os.rename(dest, old)
    _tidy(_remove, old)
    if marker.parent != dest:  # beside it, for a file
        _tidy(lambda path: path.unlink(missing_ok=True), marker)


def uninstall_bundled(
    source_dir: str | Path,
    *,
    homes: Iterable[str | Path] | None = None,
    package: str | None = None,
    orphans: bool = False,
    dry_run: bool = False,
) -> list[dict]:
    """Remove from each Claude home what :func:`install_bundled` placed for a package.

    That is: a link to an asset of ``source_dir``, dangling ones included (also those that
    lead to where the package was installed before), and a copy with the package's marker
    that nobody edited. Everything else stays: an edited copy, a folder without a marker, a
    link through another link, what another package placed (or this one, from another
    folder that still ships it), and a copy whose marker does not tell whose it is: of a
    source that is in no package, or made by an earlier version of this installer for an
    asset that is no longer there. ``orphans`` removes only what was placed for an asset that the package no longer
    ships (dropped or renamed); it raises ``ValueError`` for a ``source_dir`` without a
    ``skills`` or ``agents`` folder.

    Without ``orphans``, ``source_dir`` need not exist any more. The copies are then known
    by ``package``, the name of the import package (not of the distribution); by default it
    is the one that holds ``source_dir``, and naming another one raises ``ValueError``.

    Returns rows with the keys of :func:`install_bundled`, for what was placed here and
    for whatever else has the name of a bundled asset. ``action`` is ``"remove"`` (removed
    now, or would be under ``dry_run``), ``"conflict"`` (left alone; ``reason`` says why)
    or ``"error"``; ``method`` says what was removed, ``"symlink"`` or ``"copy"``.

    >>> uninstall_bundled("/no/such/folder", homes=["/tmp/never-used"])
    []
    """
    source_dir = Path(source_dir).expanduser().resolve()
    if orphans:
        _check_source(source_dir)
    holder = _package_of(source_dir / SKILLS_SUBDIR / "any")
    if package is not None and (
        not package.isidentifier() or holder not in (None, package)
    ):
        raise ValueError(
            f"package={package!r} is not the import package that holds {source_dir}"
            + (f": that is {holder!r}" if holder else "")
        )
    if orphans and package is not None and holder is None:
        raise ValueError(
            f"{source_dir} is in no package, so it does not say what {package!r} ships"
        )
    package = package or holder
    homes = [
        Path(h).expanduser() for h in (homes if homes is not None else claude_homes())
    ]
    rows: list[dict] = []

    def failed(row: dict, error: Exception) -> None:
        row["action"], row["reason"] = "error", str(error)
        warnings.warn(f"{row['destination']} not removed: {error}", stacklevel=3)
        rows.append(row)

    for folder, home in [
        (h / d, h) for h in homes for d in (SKILLS_SUBDIR, AGENTS_SUBDIR)
    ]:
        source = source_dir / folder.name
        try:
            entries = _entries(folder, home, source)
        except (OSError, RuntimeError) as error:
            failed(_row(home, source, folder), error)
            continue
        for dest in entries:
            src = source / dest.name
            shipped = _is_asset(src)
            if shipped and orphans:
                continue
            row = _row(home, src, dest)
            try:
                state = _placed_state(dest, src, package)
                if not state and not shipped:
                    continue  # nothing to do with this package
                same = shipped and not _is_link(dest) and _is_ours(dest, src)
                row["found"] = _found(dest, ours=same)
                row["action"] = "remove" if state == "ours" else "conflict"
                row["reason"] = {
                    "ours": "placed for this package"
                    if shipped
                    else "no longer shipped",
                    "edited": "edited since it was installed",
                    "unknown": "a copy, and its marker does not say of which package",
                    "": "not placed by this package",
                }[state]
                if state == "ours" and not dry_run:
                    method = "symlink" if _is_link(dest) else "copy"
                    _take_away(dest)
                    row["method"] = method
                rows.append(row)
            except (OSError, RuntimeError, ValueError) as error:
                failed(row, error)
    return rows


def install_counts(rows: Iterable[dict]) -> dict[str, int]:
    """Totals of :func:`install_bundled` rows by action, always with these three keys
    (and ``error`` or ``orphan`` when there is one).

    >>> install_counts([{"action": "ok"}, {"action": "install"}, {"action": "ok"}])
    {'install': 1, 'ok': 2, 'conflict': 0}
    """
    counts = {"install": 0, "ok": 0, "conflict": 0}
    for row in rows:
        counts[row["action"]] = counts.get(row["action"], 0) + 1
    return counts
