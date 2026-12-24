# PYTHON_ARGCOMPLETE_OK
"""CLI entry point for the skill package.

Usage::

    python -m skill search "react best practices"
    python -m skill create my-skill --description "My custom skill"
    python -m skill validate ./my-skill/
    python -m skill list
    python -m skill link-skills /path/to/project
    python -m skill placement .
    python -m skill migrate-placement . --to repo-skills
    python -m skill check-wheel-skills dist/my_pkg-0.1.0-py3-none-any.whl
    python -m skill install-completion
    python -m skill sources
"""

import cw

from skill import search as _search
from skill import install as _install
from skill import install_from_package as _install_from_package
from skill import install_from_github as _install_from_github
from skill import uninstall as _uninstall
from skill import create as _create
from skill import list_skills as _list_skills
from skill import validate
from skill import show as _show
from skill import link_skills as _link_skills
from skill import sources as _sources
from skill import check_dependencies
from skill.wheel import check_wheel_skills as _check_wheel_skills
from skill import layer as _layer
from skill.placement import DEFAULT_METHOD
from skill.stores import LocalSkillStore
from skill.completion import install_completion, maybe_hint_completion
from skill.cli_format import (
    format_skill_info_table,
    format_skill,
    format_path_dict,
    format_sources,
)
from typing import NoReturn


# ---------------------------------------------------------------------------
# CLI wrappers — call the real function, then format for terminal output
# ---------------------------------------------------------------------------


def search(
    query: str,
    *,
    max_results: int = 10,
    local_only: bool = False,
    backends: list[str] | None = None,
) -> str:
    """Search for skills across local index and remote backends."""
    results = _search(
        query,
        max_results=max_results,
        local_only=local_only,
        backends=backends,
    )
    return format_skill_info_table(results)


def list_skills(
    *,
    agent_target: str | None = None,
    scope: str = "all",
) -> str:
    """List locally installed skills."""
    results = _list_skills(agent_target=agent_target, scope=scope)
    return format_skill_info_table(results)


def show(key: str) -> str:
    """Read and display a skill by its canonical key."""
    skill = _show(key)
    store = LocalSkillStore()
    source_meta = store.get_source_meta(key)
    url = source_meta.get("url")
    dep_warnings = check_dependencies(skill, store=store)
    return format_skill(skill, url=url, dep_warnings=dep_warnings)


def sources() -> str:
    """List registered search backends and their status."""
    return format_sources(_sources())


def install_from_package(
    distribution: str,
    *,
    agent_targets: list[str] | None = None,
    scope: str | None = None,
    copy: bool = False,
    force: bool = False,
    project_dir: str | None = None,
) -> str:
    """Install the skills an installed distribution ships (data/skills or _skills) into agent hosts.

    --scope is project or global (default: project when --project-dir is given, else the
    config's default_scope, else project).
    Links, or copies with --copy or when the config's install_method is copy."""
    installed = _install_from_package(
        distribution,
        agent_targets=agent_targets,
        scope=scope,
        copy=copy or None,  # not asked for: the config's install_method
        force=force,
        project_dir=project_dir,
    )
    return (
        "\n".join(
            f"{name}:\n{format_path_dict(paths, verb='Installed')}"
            for name, paths in installed.items()
        )
        or f"No valid skills installed from {distribution}."
    )


def check_wheel_skills(
    wheel: str,
    *,
    repo_root: str = ".",
    package: str | None = None,
) -> str:
    """Check a built wheel holds the repository's skills/ once, as <pkg>/_skills (wheel-included-skills)."""
    import zipfile

    try:
        report = _check_wheel_skills(wheel, repo_root, package=package)
    except (FileNotFoundError, zipfile.BadZipFile) as e:
        raise SystemExit(f"Cannot read the wheel {wheel!r}: {e}") from None
    if not report.ok:
        raise SystemExit(str(report))
    return str(report)


def install(
    key: str,
    *,
    agent_targets: list[str] | None = None,
    scope: str | None = None,
    copy: bool = False,
    force: bool = False,
    project_dir: str | None = None,
) -> str:
    """Install a skill into one or more agent target directories.

    --scope is project or global (default: project when --project-dir is given, else the
    config's default_scope, else project).
    Links, or copies with --copy or when the config's install_method is copy."""
    result = _install(
        key,
        agent_targets=agent_targets,
        scope=scope,
        copy=copy or None,  # not asked for: the config's install_method
        force=force,
        project_dir=project_dir,
    )
    return format_path_dict(result, verb="Installed")


def gh_install(
    repo: str,
    names: list[str],
    *,
    agent: str = "claude-code",
    pin: str | None = None,
    scope: str | None = None,
) -> str:
    """Install skills published on GitHub (owner/repo) with ``gh skill``."""
    results = _install_from_github(repo, names, agent=agent, pin=pin, scope=scope)
    return "\n".join(f"Installed {r['name']} from {r['repo']}" for r in results)


def uninstall(
    key: str,
    *,
    agent_targets: list[str] | None = None,
    scope: str | None = None,
    project_dir: str | None = None,
) -> str:
    """Uninstall a skill from agent target directories.

    --scope is project or global (default: project when --project-dir is given, else the
    config's default_scope, else project)."""
    result = _uninstall(
        key,
        agent_targets=agent_targets,
        scope=scope,
        project_dir=project_dir,
    )
    return format_path_dict(result, verb="Removed")


def create(
    name: str,
    *,
    description: str = "",
    body: str = "",
    owner: str = "_local",
) -> str:
    """Create a new skill locally. One that exists already is left as it is."""
    try:
        skill = _create(name, description=description, body=body, owner=owner)
    except FileExistsError as e:
        raise SystemExit(str(e)) from None
    return format_skill(skill)


def layer_render(skill_dir: str, *, force: bool = False) -> str:
    """Render a specialisation's SKILL.md from its overlay.yaml and its core skill.

    ``--force`` renders over a hand-edited SKILL.md, and over the layer's own files that
    have the name of one of the core's (each is named)."""
    r = _layer.render_skill(skill_dir, force=force)
    lines = [f"{r['status']}: {r['path']} (core: {r['core']})"]
    lines += [
        f"  {f['level']} {f['code']} {f['item']}: {f['message']}" for f in r["findings"]
    ]
    lines += [f"  replaced {rel}" for rel in r.get("replaced", ())]
    return "\n".join(lines)


def layer_check(skill_dir: str, *, json: bool = False) -> str:
    """Is a specialisation's rendered SKILL.md current? Exits 1 unless it is (for CI)."""
    import json as _json

    r = _layer.check(skill_dir)
    if json:
        out = _json.dumps(r, indent=2)
    else:
        lines = [f"{r['status']}: {'; '.join(r['reasons']) or 'up to date'}"]
        lines += [
            f"  {f['level']} {f['code']} {f['item']}: {f['message']}"
            for f in r["findings"]
        ]
        out = "\n".join(lines)
    if r["status"] != "current":
        print(out)
        raise SystemExit(1)
    return out


def link_skills(
    source: str,
    *,
    target: str = "",
    copy: bool = False,
    force: bool = False,
) -> str:
    """Link skills from a directory into agent target directories.

    Copies with --copy, or when the config's install_method is copy."""
    result = _link_skills(
        source,
        target=target,
        copy=copy or None,  # not asked for: the config's install_method
        force=force,
    )
    return format_path_dict(result, verb="Linked")


def placement(repo: str, *, package: str | None = None) -> str:
    """Show which skill placement method a repository uses, and any problem."""
    from skill.placement import detect_placement

    return str(detect_placement(repo, package=package))


def migrate_placement(
    repo: str,
    *,
    to: str = DEFAULT_METHOD,
    package: str | None = None,
    apply: bool = False,
) -> str:
    """Move a repository's skills to another placement method (dry run unless --apply).

    Methods: repo-skills (default), package-data-skills, wheel-included-skills.
    Moves with git mv, re-links .claude/skills, edits pyproject where mechanical,
    then checks the result. See misc/docs/skill-placement-guide.md.
    """
    from skill.placement import apply_migration, plan_migration

    try:
        if not apply:
            steps = plan_migration(repo, to, package=package)
            if not steps:
                return f"Already {to}: nothing to do."
            return "\n".join(
                [f"Dry run: {len(steps)} step(s) to {to}; --apply runs them."]
                + [f"  {step}" for step in steps]
            )
        steps, after = apply_migration(repo, to, package=package)
    except (ValueError, RuntimeError, OSError) as e:
        raise SystemExit(str(e)) from None
    manual = [s for s in steps if s.kind == "manual"]
    done = [s for s in steps if s.kind != "manual"]
    lines = [f"Done: {len(done)} step(s)."] + [f"  {s}" for s in done]
    lines += ["Still by hand:"] + [f"  {s}" for s in manual] if manual else []
    return "\n".join(lines + ["", str(after)])


#: The commands ``skill`` exposes, in the order they appear in ``--help``.
COMMANDS = [
    search,
    install,
    install_from_package,
    check_wheel_skills,
    gh_install,
    uninstall,
    create,
    list_skills,
    validate,
    show,
    link_skills,
    layer_render,
    layer_check,
    placement,
    migrate_placement,
    sources,
    install_completion,
]


def main() -> NoReturn:
    """Entry point for the ``skill`` console script and ``python -m skill``."""
    maybe_hint_completion()
    raise SystemExit(cw.dispatch(COMMANDS))


if __name__ == "__main__":
    main()
