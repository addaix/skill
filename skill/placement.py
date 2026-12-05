"""Detect a repository's skill placement method, and move it to another one.

The methods are named in ``misc/docs/skill-placement-methods.md`` (addaix/skill#8) and
weighed against each other in ``misc/docs/skill-placement-guide.md`` (addaix/skill#9):

- ``repo-skills`` (the default): real files in ``skills/<name>/`` at the repository root;
- ``package-data-skills``: real files in ``<pkg>/data/skills/<name>/``;
- ``wheel-included-skills``: real files in ``skills/<name>/``, copied into the wheel as
  ``<pkg>/_skills/`` by a hatch ``force-include`` entry.

In every method ``.claude/skills/<name>`` is a relative symlink to the real folder (the
bridge Claude Code reads). ``plugin-marketplace`` is additive, so it is not a target.

:func:`detect_placement` reports what a repository does now; :func:`plan_migration`
lists the steps to another method without changing anything; :func:`apply_migration`
runs them (``git mv``, re-link the bridge, edit ``pyproject.toml`` where the edit is
mechanical) and checks the result.

>>> method_dir("repo-skills")
'skills'
>>> method_dir("package-data-skills", package_dir="src/my_pkg")
'src/my_pkg/data/skills'
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

from skill.wheel import (
    WHEEL_SKILLS_DIR,
    _repo_skill_md_locations,
    wheel_skills_snippet,
)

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
_PACKAGE_DATA_SUBDIR = "data/skills"
_SKILL_MARKER = "SKILL.md"
_FORCE_INCLUDE_TABLE = "[tool.hatch.build.targets.wheel.force-include]"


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
    ``.claude/skills``), ``mixed`` (more than one location), ``other`` or ``none``."""
    package: str | None = None
    package_dir: str | None = None
    backend: str | None = None
    skills: dict[str, list[str]] = field(default_factory=dict)
    """``{name: [repo-relative folders holding its real files]}``."""
    bridge: dict[str, str] = field(default_factory=dict)
    """``{name: link target}`` for ``.claude/skills`` links; ``""`` for a real folder."""
    problems: list[str] = field(default_factory=list)

    def __str__(self) -> str:
        lines = [f"method: {self.method}"]
        if self.package:
            lines.append(f"package: {self.package} ({self.package_dir})")
        for name, dirs in sorted(self.skills.items()):
            link = self.bridge.get(name)
            bridge = "no bridge link" if link is None else (link or "real folder")
            lines.append(f"  {name}: {', '.join(dirs)}  [{BRIDGE_DIR}: {bridge}]")
        lines += [f"problem: {p}" for p in self.problems]
        return "\n".join(lines)


@dataclass
class Step:
    """One change :func:`apply_migration` makes, or a ``manual`` one it only prints."""

    kind: str  # move | link | pyproject | manual
    detail: str
    src: str | None = None
    dst: str | None = None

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


def _force_included(data: dict) -> bool:
    table = (
        data.get("tool", {})
        .get("hatch", {})
        .get("build", {})
        .get("targets", {})
        .get("wheel", {})
        .get("force-include", {})
    )
    return any(
        Path(src).as_posix().rstrip("/") == _REPO_SKILLS_DIR for src in (table or {})
    )


def _bridge(repo_root: Path) -> tuple[dict[str, str], dict[str, str]]:
    """``(links, real)``: bridge entries that are links, and real skill folders in it."""
    links, real = {}, {}
    bridge = repo_root / BRIDGE_DIR
    if not bridge.is_dir():
        return links, real
    for entry in sorted(bridge.iterdir()):
        if entry.is_symlink():
            links[entry.name] = os.readlink(entry)
        elif entry.is_dir() and (entry / _SKILL_MARKER).is_file():
            real[entry.name] = entry.relative_to(repo_root).as_posix()
    return links, real


def _method_of(folder: str, package_dir: str | None, wheel_included: bool) -> str:
    parent = folder.rsplit("/", 1)[0]
    if parent == _REPO_SKILLS_DIR:
        return "wheel-included-skills" if wheel_included else "repo-skills"
    if package_dir and parent == f"{package_dir}/{_PACKAGE_DATA_SUBDIR}":
        return "package-data-skills"
    if parent == BRIDGE_DIR:
        return "claude-only"
    return "other"


def detect_placement(repo_root=".", *, package: str | None = None) -> Placement:
    """The placement method ``repo_root`` uses now, with any problem found."""
    root = Path(repo_root).resolve()
    data = _pyproject(root)
    pkg, pkg_dir = _package_dir(root, data, package)
    wheel_included = _force_included(data)
    skills = _repo_skill_md_locations(root)
    links, real = _bridge(root)
    for name, folder in real.items():
        skills.setdefault(name, []).append(folder)

    methods = {
        _method_of(folder, pkg_dir, wheel_included)
        for folders in skills.values()
        for folder in folders
    }
    if not methods:
        method = "none"
    elif len(methods) == 1:
        (method,) = methods
    else:
        method = "mixed"

    problems = []
    for name, folders in sorted(skills.items()):
        if len(folders) > 1:
            problems.append(
                f"{name!r} has real files in {len(folders)} places "
                f"({', '.join(folders)}): gh skill reports a duplicate"
            )
    for name, target in sorted(links.items()):
        link = root / BRIDGE_DIR / name
        if os.path.isabs(target):
            problems.append(f"{BRIDGE_DIR}/{name} is an absolute link ({target})")
        if not link.exists():
            problems.append(f"{BRIDGE_DIR}/{name} is a broken link ({target})")
    if wheel_included and not any(
        f.startswith(f"{_REPO_SKILLS_DIR}/") for fs in skills.values() for f in fs
    ):
        problems.append("pyproject force-includes skills/, which holds no skill")
    return Placement(
        repo_root=root,
        method=method,
        package=pkg,
        package_dir=pkg_dir,
        backend=_backend(data),
        skills=skills,
        bridge={**links, **{n: "" for n in real}},
        problems=problems,
    )


# ------------------------------------------------------------------------ planning


def plan_migration(
    repo_root=".", to: str = DEFAULT_METHOD, *, package: str | None = None
) -> list[Step]:
    """The steps that move ``repo_root`` to method ``to``. Changes nothing.

    Raises ``ValueError`` when a skill has real files in more than one place: which
    copy is the real one is a decision for the maintainer, not for a tool.
    """
    state = detect_placement(repo_root, package=package)
    dest = method_dir(to, package_dir=state.package_dir)
    duplicates = [p for p in state.problems if "real files in" in p]
    if duplicates:
        raise ValueError(
            "consolidate first, keeping one copy of each skill: "
            + "; ".join(duplicates)
        )
    steps: list[Step] = []
    for name, (folder,) in sorted(state.skills.items()):
        target = f"{dest}/{name}"
        if folder != target:
            steps.append(Step("move", f"{folder} -> {target}", folder, target))
        bridge_link = os.path.relpath(target, BRIDGE_DIR)
        if state.bridge.get(name) != bridge_link:
            steps.append(
                Step("link", f"{BRIDGE_DIR}/{name} -> {bridge_link}", None, name)
            )
    steps += _pyproject_steps(state, to)
    steps += _reference_steps(state, steps)
    return steps


def _reference_steps(state: Placement, steps: list[Step]) -> list[Step]:
    """A manual step naming the tracked files that mention a folder being emptied:
    code that reads skills at run time (an ``install_skills`` helper,
    ``importlib.resources``), docs and CI must follow the move by hand."""
    old = sorted({s.src.rsplit("/", 1)[0] for s in steps if s.kind == "move"})
    if not old or not _in_git(state.repo_root):
        return []
    moved = tuple(f"{folder}/" for folder in old)
    out = subprocess.run(
        [
            "git",
            "-C",
            str(state.repo_root),
            "grep",
            "-l",
            "-F",
            *sum((["-e", f] for f in old), []),
        ],
        capture_output=True,
        text=True,
    )
    files = [f for f in out.stdout.splitlines() if not f.startswith(moved)]
    if not files:
        return []
    return [
        Step(
            "manual",
            f"update what names {', '.join(old)} (code that reads the skills at run "
            f"time, docs, CI): {', '.join(files)}",
        )
    ]


def _pyproject_steps(state: Placement, to: str) -> list[Step]:
    wheel_included = state.method == "wheel-included-skills" or (
        _force_included(_pyproject(state.repo_root))
    )
    steps = []
    if to == "wheel-included-skills" and not wheel_included:
        if state.backend == "hatch" and state.package:
            steps.append(
                Step(
                    "pyproject",
                    f'add "{_REPO_SKILLS_DIR}" = "{state.package}/{WHEEL_SKILLS_DIR}" '
                    "to [tool.hatch.build.targets.wheel.force-include]",
                    "add",
                )
            )
        else:
            recipe = (
                wheel_skills_snippet(state.package, backend="setuptools")
                if state.backend == "setuptools" and state.package
                else "see skill.wheel.wheel_skills_snippet"
            )
            steps.append(
                Step("manual", f"put skills/ into the wheel by hand:\n{recipe}")
            )
    if to != "wheel-included-skills" and wheel_included:
        steps.append(
            Step(
                "pyproject",
                f'remove the "{_REPO_SKILLS_DIR}" entry of '
                "[tool.hatch.build.targets.wheel.force-include]",
                "remove",
            )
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


# ------------------------------------------------------------------------ applying


def _in_git(root: Path) -> bool:
    out = subprocess.run(
        ["git", "-C", str(root), "rev-parse", "--is-inside-work-tree"],
        capture_output=True,
        text=True,
    )
    return out.returncode == 0 and out.stdout.strip() == "true"


def _tracked(root: Path, path: str) -> bool:
    out = subprocess.run(
        ["git", "-C", str(root), "ls-files", "--error-unmatch", "--", path],
        capture_output=True,
        text=True,
    )
    return out.returncode == 0


def _move(root: Path, src: str, dst: str, *, git: bool) -> None:
    (root / dst).parent.mkdir(parents=True, exist_ok=True)
    if git and _tracked(root, src):
        subprocess.run(["git", "-C", str(root), "mv", src, dst], check=True)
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
    link.symlink_to(target)
    if git:
        subprocess.run(
            ["git", "-C", str(root), "add", f"{BRIDGE_DIR}/{name}"], check=True
        )


def _edit_pyproject(root: Path, action: str, package: str | None) -> None:
    path = root / "pyproject.toml"
    text = path.read_text()
    entry = re.compile(rf'^\s*"?{_REPO_SKILLS_DIR}"?\s*=\s*"[^"]*"\s*$', re.M)
    if action == "add":
        line = f'"{_REPO_SKILLS_DIR}" = "{package}/{WHEEL_SKILLS_DIR}"'
        if _FORCE_INCLUDE_TABLE in text:
            text = text.replace(
                _FORCE_INCLUDE_TABLE, f"{_FORCE_INCLUDE_TABLE}\n{line}", 1
            )
        else:
            text = text.rstrip("\n") + "\n\n" + wheel_skills_snippet(package) + "\n"
    else:
        start = text.find(_FORCE_INCLUDE_TABLE)
        if start < 0:
            return
        end = text.find("\n[", start + 1)
        end = len(text) if end < 0 else end + 1
        table = entry.sub("", text[start:end])
        body = [ln for ln in table.splitlines()[1:] if ln.strip()]
        table = table if body else ""
        text = text[:start] + re.sub(r"\n{3,}", "\n\n", table) + text[end:]
        text = re.sub(r"\n{3,}", "\n\n", text).rstrip("\n") + "\n"
    path.write_text(text)


def apply_migration(
    repo_root=".", to: str = DEFAULT_METHOD, *, package: str | None = None
) -> tuple[list[Step], Placement]:
    """Run :func:`plan_migration`'s steps; return them and the placement after.

    Moves use ``git mv`` for tracked folders, so history follows. ``manual`` steps
    are returned, not run. Raises ``RuntimeError`` when the result is not ``to`` or
    still has a problem.
    """
    root = Path(repo_root).resolve()
    steps = plan_migration(root, to, package=package)
    state = detect_placement(root, package=package)
    git = _in_git(root)
    for step in steps:
        if step.kind == "move":
            _move(root, step.src, step.dst, git=git)
    for step in steps:
        if step.kind == "link":
            dest = method_dir(to, package_dir=state.package_dir)
            target = os.path.relpath(f"{dest}/{step.dst}", BRIDGE_DIR)
            _link(root, step.dst, target, git=git)
        elif step.kind == "pyproject":
            _edit_pyproject(root, step.src, state.package)
    after = detect_placement(root, package=package)
    if state.skills and after.method != to:
        raise RuntimeError(f"expected {to} after the migration, found:\n{after}")
    if after.problems:
        raise RuntimeError(f"the migration left problems:\n{after}")
    return steps, after
