"""Detect a repository's skill placement method, and move it to another one.

The methods are named in ``misc/docs/skill-placement-methods.md`` (addaix/skill#8) and
weighed against each other in ``misc/docs/skill-placement-guide.md`` (addaix/skill#9):

- ``repo-skills`` (the default): real files in ``skills/<name>/`` at the repository root;
- ``package-data-skills``: real files in ``<pkg>/data/skills/<name>/``;
- ``wheel-included-skills``: real files in ``skills/<name>/``, which the build copies into
  the wheel as ``<pkg>/_skills/`` (a hatch ``force-include`` entry).

In every method ``.claude/skills/<name>`` is a relative symlink to the real folder (the
bridge Claude Code reads). ``plugin-marketplace`` is additive, so it is not a target.

:func:`detect_placement` reports what a repository does now; :func:`plan_migration`
lists the steps to another method without changing anything, and refuses when a step
could not be done safely; :func:`apply_migration` checks every step first, then runs
them (``git mv``, re-link the bridge, edit ``pyproject.toml`` where the edit is
mechanical and verified) and checks the result. Bridge links are POSIX symlinks.

>>> method_dir("repo-skills")
'skills'
>>> method_dir("package-data-skills", package_dir="src/my_pkg")
'src/my_pkg/data/skills'
"""

from __future__ import annotations

import posixpath
import re
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

from skill.install import PACKAGE_SKILLS_SUBPATHS, _maps_skills_into_wheel
from skill.wheel import WHEEL_SKILLS_DIR, repo_skill_md_locations, wheel_skills_snippet

try:  # Python 3.11+
    import tomllib
except ModuleNotFoundError:  # pragma: no cover - exercised on 3.10 only
    import tomli as tomllib

__all__ = [
    "PLACEMENT_METHODS",
    "DEFAULT_METHOD",
    "Placement",
    "Step",
    "method_dir",
    "detect_placement",
    "plan_migration",
    "apply_migration",
]

#: The methods a repository can be moved to, default first.
PLACEMENT_METHODS = ("repo-skills", "package-data-skills", "wheel-included-skills")

#: The method a package uses unless a reason in the placement guide says otherwise.
DEFAULT_METHOD = "repo-skills"

#: Where Claude Code reads a project's skills; each entry links to the real folder.
BRIDGE_DIR = ".claude/skills"

_REPO_SKILLS_DIR = "skills"
_PACKAGE_DATA_SUBDIR = "/".join(PACKAGE_SKILLS_SUBPATHS[0])  # data/skills
_SKILL_MARKER = "SKILL.md"
_FORCE_INCLUDE_TABLE = "[tool.hatch.build.targets.wheel.force-include]"
#: Files whose text may read the skills folder at run time or ship it.
_CODE_GLOBS = ("*.py", "*.toml", "*.cfg", "*.in", "*.yml", "*.yaml", "*.json")


def method_dir(method: str, *, package_dir: str | None = None) -> str:
    """The repository-relative folder that holds the real skill files of ``method``."""
    if method in ("repo-skills", "wheel-included-skills"):
        return _REPO_SKILLS_DIR
    if method == "package-data-skills":
        if not package_dir:
            raise ValueError(
                "package-data-skills needs the import package: pass package=..."
            )
        return f"{package_dir}/{_PACKAGE_DATA_SUBDIR}"
    raise ValueError(
        f"unknown placement method {method!r}; one of {', '.join(PLACEMENT_METHODS)}"
    )


@dataclass
class Placement:
    """What a repository does now: its method, its skills and its bridge links."""

    repo_root: Path
    method: str
    """One of :data:`PLACEMENT_METHODS`, or ``claude-only`` (real files only in
    ``.claude/skills``), ``mixed`` (more than one location) or ``none``."""
    package: str | None = None
    package_dir: str | None = None
    backend: str | None = None
    skills: dict[str, list[str]] = field(default_factory=dict)
    """``{name: [repo-relative folders holding its real files]}``, in placement
    locations only."""
    others: list[str] = field(default_factory=list)
    """Skill folders outside every placement location (test fixtures, a second
    package): reported, never moved."""
    linked: list[str] = field(default_factory=list)
    """Skill folders in a placement location that are symlinks: never moved."""
    bridge: dict[str, str] = field(default_factory=dict)
    """``{name: link target}`` for ``.claude/skills`` links; ``""`` for a real folder."""
    problems: list[str] = field(default_factory=list)

    @property
    def duplicates(self) -> dict[str, list[str]]:
        """Skills with real files in more than one place."""
        return {n: dirs for n, dirs in self.skills.items() if len(dirs) > 1}

    def __str__(self) -> str:
        lines = [f"method: {self.method}"]
        if self.package:
            lines.append(f"package: {self.package} ({self.package_dir})")
        for name, dirs in sorted(self.skills.items()):
            link = self.bridge.get(name)
            bridge = "no bridge link" if link is None else (link or "real folder")
            lines.append(f"  {name}: {', '.join(dirs)}  [{BRIDGE_DIR}: {bridge}]")
        if self.others:
            lines.append(
                f"not a placement location (left alone): {', '.join(self.others)}"
            )
        lines += [f"problem: {p}" for p in self.problems]
        return "\n".join(lines)


@dataclass
class Step:
    """One change :func:`apply_migration` makes, or a ``manual`` one it only prints."""

    kind: str  # move | link | pyproject | manual
    detail: str
    src: str | None = None
    dst: str | None = None
    content: str | None = None  # a pyproject step's new file text

    def __str__(self) -> str:
        return f"{self.kind}: {self.detail}"


# ----------------------------------------------------------------------- detection


def _pyproject(repo_root: Path) -> dict:
    path = repo_root / "pyproject.toml"
    if not path.is_file():
        return {}
    with path.open("rb") as f:
        return tomllib.load(f)


def _backend(data: dict) -> str | None:
    name = (data.get("build-system") or {}).get("build-backend") or ""
    if "hatchling" in name:
        return "hatch"
    if "setuptools" in name:
        return "setuptools"
    return name or None


def _package_dir(repo_root: Path, data: dict, package: str | None):
    """``(package, repo-relative folder)``, from ``package`` or the project name."""
    candidates = [package] if package else []
    name = (data.get("project") or {}).get("name")
    if name and not package:
        candidates.append(re.sub(r"[-.]+", "_", name).lower())
    if not package:
        candidates.append(re.sub(r"[-.]+", "_", repo_root.name).lower())
    for pkg in candidates:
        for base in ("", "src/"):
            if (repo_root / base / pkg / "__init__.py").is_file():
                return pkg, f"{base}{pkg}"
    if package:
        return package, package
    return None, None


def _bridge(repo_root: Path) -> tuple[dict[str, str], dict[str, str]]:
    """``(links, real)``: bridge entries that are links, and real skill folders in it."""
    links, real = {}, {}
    bridge = repo_root / BRIDGE_DIR
    if not bridge.is_dir():
        return links, real
    for entry in sorted(bridge.iterdir()):
        if entry.is_symlink():
            # readlink gives backslashes on Windows; compare as POSIX paths
            links[entry.name] = str(entry.readlink()).replace("\\", "/")
        elif entry.is_dir() and (entry / _SKILL_MARKER).is_file():
            real[entry.name] = entry.relative_to(repo_root).as_posix()
    return links, real


def _outermost(found: dict[str, list[str]]) -> dict[str, list[str]]:
    """Drop skill folders that sit inside another skill folder (a skill's own
    ``examples/skills/x``): they move with it."""
    every = [f for folders in found.values() for f in folders]
    kept: dict[str, list[str]] = {}
    for name, folders in found.items():
        outer = [f for f in folders if not any(f.startswith(o + "/") for o in every)]
        if outer:
            kept[name] = outer
    return kept


def _location_method(folder: str, package_dir: str | None, wheel_included: bool):
    parent = folder.rsplit("/", 1)[0]
    if parent == _REPO_SKILLS_DIR:
        return "wheel-included-skills" if wheel_included else "repo-skills"
    if package_dir and parent == f"{package_dir}/{_PACKAGE_DATA_SUBDIR}":
        return "package-data-skills"
    if parent == BRIDGE_DIR:
        return "claude-only"
    return None


def _linked_skill_folders(root: Path, parents: list[str]) -> list[str]:
    """Skill folders in placement locations that are symlinks (left unmoved)."""
    found = []
    for parent in parents:
        here = root / parent
        if here.is_dir():
            for entry in sorted(here.iterdir()):
                if entry.is_symlink() and (entry / _SKILL_MARKER).is_file():
                    found.append(entry.relative_to(root).as_posix())
    return found


def detect_placement(repo_root=".", *, package: str | None = None) -> Placement:
    """The placement method ``repo_root`` uses now, with any problem found."""
    root = Path(repo_root).resolve()
    data = _pyproject(root)
    pkg, pkg_dir = _package_dir(root, data, package)
    wheel_included = _maps_skills_into_wheel(root, (_REPO_SKILLS_DIR,))
    found = repo_skill_md_locations(root)
    links, real = _bridge(root)
    for name, folder in real.items():
        found.setdefault(name, []).append(folder)
    found = _outermost(found)

    skills: dict[str, list[str]] = {}
    others: list[str] = []
    methods = set()
    for name, folders in sorted(found.items()):
        for folder in folders:
            method = _location_method(folder, pkg_dir, wheel_included)
            if method is None:
                others.append(folder)
            else:
                methods.add(method)
                skills.setdefault(name, []).append(folder)
    method = "none" if not methods else methods.pop() if len(methods) == 1 else "mixed"

    problems = []
    for name, folders in sorted(skills.items()):
        if len(folders) > 1:
            problems.append(
                f"{name!r} has real files in {len(folders)} places "
                f"({', '.join(folders)}): gh skill reports a duplicate"
            )
    for name, target in sorted(links.items()):
        if Path(target).is_absolute():
            problems.append(f"{BRIDGE_DIR}/{name} is an absolute link ({target})")
        if not (root / BRIDGE_DIR / name).exists():
            problems.append(f"{BRIDGE_DIR}/{name} is a broken link ({target})")
    parents = [_REPO_SKILLS_DIR] + (
        [f"{pkg_dir}/{_PACKAGE_DATA_SUBDIR}"] if pkg_dir else []
    )
    linked = _linked_skill_folders(root, parents)
    for folder in linked:
        problems.append(f"{folder} is a symlinked skill folder: keep real files there")
    if wheel_included and not any(
        f.startswith(f"{_REPO_SKILLS_DIR}/") for fs in skills.values() for f in fs
    ):
        problems.append("pyproject puts skills/ in the wheel, but it holds no skill")
    return Placement(
        repo_root=root,
        method=method,
        package=pkg,
        package_dir=pkg_dir,
        backend=_backend(data),
        skills=skills,
        others=others,
        linked=linked,
        bridge={**links, **{n: "" for n in real}},
        problems=problems,
    )


# ------------------------------------------------------------------------ planning


def _bridge_target(dest: str, name: str) -> str:
    return posixpath.relpath(f"{dest}/{name}", BRIDGE_DIR)


def _plan(root: Path, to: str, package: str | None) -> tuple[Placement, list[Step]]:
    state = detect_placement(root, package=package)
    dest = method_dir(to, package_dir=state.package_dir)
    refusals = [
        f"consolidate first, keeping one copy of {name!r} ({', '.join(dirs)})"
        for name, dirs in sorted(state.duplicates.items())
    ]
    refusals += [
        f"{folder} is a symlink: replace it with the real files, or remove it"
        for folder in state.linked
    ]
    steps: list[Step] = []
    moving_from = set()
    for name, folders in sorted(state.skills.items()):
        if len(folders) != 1:
            continue
        (folder,) = folders
        target = f"{dest}/{name}"
        if folder != target:
            if (root / target).exists() or (root / target).is_symlink():
                refusals.append(f"{target} already exists; move or merge it first")
            steps.append(Step("move", f"{folder} -> {target}", folder, target))
            moving_from.add(folder)
        bridge_link = _bridge_target(dest, name)
        if state.bridge.get(name) != bridge_link:
            entry = root / BRIDGE_DIR / name
            in_the_way = (
                entry.exists()
                and not entry.is_symlink()
                and entry.relative_to(root).as_posix() not in moving_from
            )
            if in_the_way:
                refusals.append(
                    f"{BRIDGE_DIR}/{name} is a real folder that is not a skill"
                )
            steps.append(
                Step("link", f"{BRIDGE_DIR}/{name} -> {bridge_link}", None, name)
            )
    if refusals:
        raise ValueError("cannot migrate safely:\n  " + "\n  ".join(refusals))
    steps += _pyproject_steps(state, to)
    steps += _reference_steps(state, steps)
    if state.others:
        steps.append(
            Step(
                "manual",
                "left alone (not a placement location): " + ", ".join(state.others),
            )
        )
    return state, steps


def plan_migration(
    repo_root=".", to: str = DEFAULT_METHOD, *, package: str | None = None
) -> list[Step]:
    """The steps that move ``repo_root`` to method ``to``. Changes nothing.

    Raises ``ValueError`` when a step could not be done safely: a skill with real
    files in two places (which copy is real is the maintainer's call), a
    destination that already exists, a real non-skill folder where a bridge link
    goes.
    """
    return _plan(Path(repo_root).resolve(), to, package)[1]


def _edited_pyproject(root: Path, action: str, package: str | None) -> str | None:
    """The ``pyproject.toml`` text after the force-include edit, or ``None`` when
    the edit is not mechanical (an inline table, a dotted key...): the result
    must parse, carry the intended entry, and leave every other setting equal."""
    path = root / "pyproject.toml"
    with path.open(newline="") as f:
        text = f.read()
    nl = "\r\n" if "\r\n" in text else "\n"
    entry = re.compile(
        r"""^[ \t]*(["']?)\.?/?skills/?\1[ \t]*=[ \t]*(["'])[^"'\r\n]*\2[ \t]*(#[^\r\n]*)?\r?\n?""",
        re.M,
    )
    if action == "add":
        line = f'"{_REPO_SKILLS_DIR}" = "{package}/{WHEEL_SKILLS_DIR}"'
        if _FORCE_INCLUDE_TABLE in text:
            new = text.replace(
                _FORCE_INCLUDE_TABLE, f"{_FORCE_INCLUDE_TABLE}{nl}{line}", 1
            )
        else:
            snippet = wheel_skills_snippet(package).replace("\n", nl)
            new = text.rstrip("\r\n") + nl + nl + snippet + nl
    else:
        start = text.find(_FORCE_INCLUDE_TABLE)
        if start < 0:
            return None
        end = text.find(f"{nl}[", start + 1)
        end = len(text) if end < 0 else end + len(nl)
        table = entry.sub("", text[start:end])
        if not [ln for ln in table.splitlines()[1:] if ln.strip()]:
            table = ""
        new = re.sub(
            f"({re.escape(nl)}){{3,}}", nl + nl, text[:start] + table + text[end:]
        )
        new = new.rstrip("\r\n") + nl
    try:
        before, after = tomllib.loads(text), tomllib.loads(new)
    except tomllib.TOMLDecodeError:
        return None
    if _skills_in_wheel(after) != (action == "add"):
        return None
    if _without_skills_entry(before) != _without_skills_entry(after):
        return None
    return new


def _force_include(data: dict) -> dict:
    wheel = (
        data.get("tool", {}).get("hatch", {}).get("build", {}).get("targets", {})
    ).get("wheel", {})
    return wheel.get("force-include", {}) if isinstance(wheel, dict) else {}


def _is_skills_key(key: str) -> bool:
    return key.strip("./").rstrip("/") == _REPO_SKILLS_DIR


def _skills_in_wheel(data: dict) -> bool:
    return any(_is_skills_key(k) for k in _force_include(data))


def _without_skills_entry(data: dict) -> dict:
    """``data`` with the skills force-include entry (and the table, once empty)
    removed: what must be equal before and after an edit."""
    import copy

    data = copy.deepcopy(data)
    wheel = (
        data.get("tool", {}).get("hatch", {}).get("build", {}).get("targets", {})
    ).get("wheel")
    if isinstance(wheel, dict) and isinstance(wheel.get("force-include"), dict):
        kept = {
            k: v for k, v in wheel["force-include"].items() if not _is_skills_key(k)
        }
        if kept:
            wheel["force-include"] = kept
        else:
            del wheel["force-include"]
    return _prune(data)


def _prune(data):
    """Drop tables left empty, so adding a table and removing it compare equal."""
    if not isinstance(data, dict):
        return data
    pruned = {k: _prune(v) for k, v in data.items()}
    return {k: v for k, v in pruned.items() if v != {}}


def _pyproject_steps(state: Placement, to: str) -> list[Step]:
    root = state.repo_root
    wheel_included = _maps_skills_into_wheel(root, (_REPO_SKILLS_DIR,))
    steps = []
    if to == "wheel-included-skills" and not wheel_included:
        edited = (
            _edited_pyproject(root, "add", state.package)
            if state.backend == "hatch" and state.package
            else None
        )
        if edited is not None:
            steps.append(
                Step(
                    "pyproject",
                    f'add "{_REPO_SKILLS_DIR}" = "{state.package}/{WHEEL_SKILLS_DIR}" '
                    "to [tool.hatch.build.targets.wheel.force-include]",
                    content=edited,
                )
            )
        else:
            backend = "setuptools" if state.backend == "setuptools" else "hatch"
            recipe = wheel_skills_snippet(state.package or "<pkg>", backend=backend)
            steps.append(Step("manual", f"put skills/ into the wheel:\n{recipe}"))
    if to != "wheel-included-skills" and wheel_included:
        edited = (
            _edited_pyproject(root, "remove", state.package)
            if state.backend == "hatch"
            else None
        )
        if edited is not None:
            steps.append(
                Step(
                    "pyproject",
                    f'remove the "{_REPO_SKILLS_DIR}" entry of '
                    "[tool.hatch.build.targets.wheel.force-include]",
                    content=edited,
                )
            )
        else:
            steps.append(
                Step("manual", "remove the entry that puts skills/ into the wheel")
            )
    if to == "package-data-skills" and state.backend != "hatch":
        steps.append(
            Step(
                "manual",
                f"make the wheel carry {state.package_dir}/{_PACKAGE_DATA_SUBDIR} "
                "(setuptools: package-data); then check with "
                "`python -m build --wheel` and `unzip -l dist/*.whl`",
            )
        )
    return steps


def _reference_steps(state: Placement, steps: list[Step]) -> list[Step]:
    """A manual step naming the code and config files that mention the package-data
    folder being emptied: what reads skills at run time must follow the move."""
    old = sorted(
        {s.src.rsplit("/", 1)[0] for s in steps if s.kind == "move"}
        - {_REPO_SKILLS_DIR, BRIDGE_DIR}
    )
    if not old or not _in_git(state.repo_root):
        return []
    patterns = sorted(
        {*old, _PACKAGE_DATA_SUBDIR, '"data" / "skills"', '"data", "skills"'}
    )
    out = subprocess.run(
        ["git", "-C", str(state.repo_root), "grep", "-l", "-F"]
        + [arg for p in patterns for arg in ("-e", p)]
        + ["--", *_CODE_GLOBS],
        capture_output=True,
        text=True,
    )
    moved = tuple(f"{folder}/" for folder in old)
    files = [f for f in out.stdout.splitlines() if not f.startswith(moved)]
    if not files:
        return []
    return [
        Step(
            "manual",
            f"update what names {', '.join(old)} (code that reads the skills at run "
            f"time, packaging, CI): {', '.join(files)}",
        )
    ]


# ------------------------------------------------------------------------ applying


def _git(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", "-C", str(root), *args], capture_output=True, text=True
    )


def _in_git(root: Path) -> bool:
    out = _git(root, "rev-parse", "--is-inside-work-tree")
    return out.returncode == 0 and out.stdout.strip() == "true"


def _move(root: Path, src: str, dst: str, *, git: bool) -> None:
    if (root / dst).exists() or (root / dst).is_symlink():
        raise FileExistsError(f"{dst} already exists")
    (root / dst).parent.mkdir(parents=True, exist_ok=True)
    tracked = (
        git and _git(root, "ls-files", "--error-unmatch", "--", src).returncode == 0
    )
    if tracked:
        out = _git(root, "mv", src, dst)
        if out.returncode != 0:
            raise OSError(f"git mv {src} {dst} failed: {out.stderr.strip()}")
    else:
        shutil.move(str(root / src), str(root / dst))
    parent = (root / src).parent
    while parent != root and parent.is_dir() and not any(parent.iterdir()):
        parent.rmdir()  # an emptied folder, never one holding anything
        parent = parent.parent


def _link(root: Path, name: str, target: str, *, git: bool) -> None:
    link = root / BRIDGE_DIR / name
    link.parent.mkdir(parents=True, exist_ok=True)
    if link.is_symlink():
        link.unlink()
    elif link.exists():
        raise FileExistsError(f"{link} is a real file or folder; move it first")
    # Windows needs a directory link and native separators; POSIX ignores both.
    link.symlink_to(Path(target), target_is_directory=True)
    rel = f"{BRIDGE_DIR}/{name}"
    if git and _git(root, "check-ignore", "-q", rel).returncode != 0:
        _git(root, "add", rel)


def apply_migration(
    repo_root=".", to: str = DEFAULT_METHOD, *, package: str | None = None
) -> tuple[list[Step], Placement]:
    """Check every step, run them, and return them with the placement after.

    The checks of :func:`plan_migration` run before the first change. Moves use
    ``git mv`` for tracked folders, so history follows. ``manual`` steps are
    returned, not run. Raises ``RuntimeError`` when the result is not ``to`` or has
    a problem it did not have before, unless a manual step explains why.
    """
    root = Path(repo_root).resolve()
    state, steps = _plan(root, to, package)
    dest = method_dir(to, package_dir=state.package_dir)
    git = _in_git(root)
    for step in steps:
        if step.kind == "move":
            _move(root, step.src, step.dst, git=git)
    for step in steps:
        if step.kind == "link":
            _link(root, step.dst, _bridge_target(dest, step.dst), git=git)
        elif step.kind == "pyproject":
            with (root / "pyproject.toml").open("w", newline="") as f:
                f.write(step.content)
    after = detect_placement(root, package=package)
    if not any(s.kind == "manual" for s in steps):
        if state.skills and after.method != to:
            raise RuntimeError(f"expected {to} after the migration, found:\n{after}")
        if any(p not in state.problems for p in after.problems):
            raise RuntimeError(f"the migration left problems:\n{after}")
    return steps, after
