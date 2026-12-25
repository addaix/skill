"""Installation logic: symlink/copy skills into agent target directories.

Also provides :func:`install_from_github`, a thin wrapper over the ``gh skill``
CLI that any package can call programmatically to install skills it ships on
GitHub into the user's agent host.
"""

import os
import re
import shutil
import subprocess
import sys
import warnings
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path

from skill.base import Skill, _has_skill_md, _load_skill
from skill.bundled import HISTORIES, _has_additions, _package_of
from skill.overlay import _front_matter_end, mark_pattern, sha256_text, stamp, unstamp
from skill.stores import LocalSkillStore
from skill.translate import translators
from skill.util import ParsedKey, find_project_root
from skill.config import SkillConfig, load_config
from skill.registry import Registry
from skill.tree import file_digest, files_digest, tree_files
from skill.util import INSTALL_MARKER as _INSTALL_MARKER
from skill.util import LAYER_MARKER, RULES_FILE_MARKER
from skill.create import _validate_skill, check_dependencies


# ---------------------------------------------------------------------------
# Agent target registry
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class AgentTarget:
    """Describes where an agent expects skills to be installed.

    Path templates support ``{home}``, ``{project}``, and ``{name}`` placeholders.

    >>> str(AgentTarget(name='test', project_path='{project}/.test/{name}').format_project_path('/proj', 'my-skill'))
    '/proj/.test/my-skill'
    """

    name: str
    global_path: str | None = None
    project_path: str | None = None
    format: str = "skill.md"
    needs_translation: bool = False
    # True: the translation is one ``## name`` section of a shared file (Copilot, Gemini)
    appends: bool = False
    # The host this target installs for, when it differs from ``name`` (the rules-file
    # target ``cursor-rules`` is for host ``cursor``). Lets a caller find every way a
    # skill can be installed for one host.
    host: str | None = None

    @property
    def host_name(self) -> str:
        """The host this target serves: ``host`` when set, else ``name``.

        >>> AgentTarget(name='cursor-rules', host='cursor').host_name
        'cursor'
        >>> AgentTarget(name='codex').host_name
        'codex'
        """
        return self.host or self.name

    def format_global_path(self, name: str) -> Path | None:
        if self.global_path is None:
            return None
        return Path(self.global_path.format(home=Path.home(), name=name))

    def format_project_path(self, project: str | Path, name: str) -> Path | None:
        if self.project_path is None:
            return None
        return Path(self.project_path.format(project=project, name=name))


agent_targets: Registry[AgentTarget] = Registry("agent_targets")
"""Registry of agent targets (e.g., claude-code, cursor, copilot)."""

agent_targets.register(
    "claude-code",
    AgentTarget(
        name="claude-code",
        global_path="{home}/.claude/skills/{name}",
        project_path="{project}/.claude/skills/{name}",
        format="skill.md",
    ),
)
# Codex reads SKILL.md folders natively (``.agents/skills`` from cwd up to the repo
# root, and ``~/.agents/skills``) and follows symlinks: a lossless target like
# claude-code. https://developers.openai.com/codex/skills
agent_targets.register(
    "codex",
    AgentTarget(
        name="codex",
        global_path="{home}/.agents/skills/{name}",
        project_path="{project}/.agents/skills/{name}",
        format="skill.md",
    ),
)
# Hosts that now read SKILL.md folders natively (per each host's own skills docs, as
# tabulated by `npx skills` 1.9.0: https://github.com/vercel-labs/skills/blob/main/docs/agents.md).
# Cursor, Copilot, Gemini CLI and Cline share the cross-host ``.agents/skills`` project
# folder with Codex, so one install serves all of them; their user-level folders differ.
_NATIVE_HOSTS = {
    # name: (global_path, project_path)
    "cursor": ("{home}/.cursor/skills/{name}", "{project}/.agents/skills/{name}"),
    "copilot": ("{home}/.copilot/skills/{name}", "{project}/.agents/skills/{name}"),
    "gemini": ("{home}/.gemini/skills/{name}", "{project}/.agents/skills/{name}"),
    "cline": ("{home}/.agents/skills/{name}", "{project}/.agents/skills/{name}"),
    "windsurf": (
        "{home}/.codeium/windsurf/skills/{name}",
        "{project}/.windsurf/skills/{name}",
    ),
}
for _name, (_global, _project) in _NATIVE_HOSTS.items():
    agent_targets.register(
        _name,
        AgentTarget(
            name=_name, global_path=_global, project_path=_project, format="skill.md"
        ),
    )

# The older rules-file translations, kept reachable under explicit names for anyone
# who wants a rules file (or to uninstall one an earlier version wrote). They are lossy:
# ``skill.translate`` warns about the fields it drops.
agent_targets.register(
    "cursor-rules",
    AgentTarget(
        name="cursor-rules",
        host="cursor",
        project_path="{project}/.cursor/rules/{name}.mdc",
        format="mdc",
        needs_translation=True,
    ),
)
agent_targets.register(
    "copilot-instructions",
    AgentTarget(
        name="copilot-instructions",
        host="copilot",
        project_path="{project}/.github/copilot-instructions.md",
        format="copilot_md",
        needs_translation=True,
        appends=True,
    ),
)
agent_targets.register(
    "windsurf-rules",
    AgentTarget(
        name="windsurf-rules",
        host="windsurf",
        project_path="{project}/.windsurf/rules/{name}.md",
        format="windsurf_md",
        needs_translation=True,
    ),
)
agent_targets.register(
    "cline-rules",
    AgentTarget(
        name="cline-rules",
        host="cline",
        project_path="{project}/.clinerules/{name}.md",
        format="clinerules_md",
        needs_translation=True,
    ),
)
agent_targets.register(
    "gemini-md",
    AgentTarget(
        name="gemini-md",
        host="gemini",
        project_path="{project}/GEMINI.md",
        format="gemini_md",
        needs_translation=True,
        appends=True,
    ),
)

# Keep AGENT_TARGETS as a backward-compatible alias
AGENT_TARGETS = agent_targets


# ---------------------------------------------------------------------------
# Install skills published on GitHub via the ``gh skill`` CLI
# ---------------------------------------------------------------------------

_GH_INSTALL_URL = "https://cli.github.com/"
_GH_SKILL_DOCS_URL = "https://cli.github.com/manual/gh_skill"


def install_from_github(
    repo: str,
    names,
    *,
    agent: str = "claude-code",
    preview: bool = False,
    pin: str | None = None,
    scope: str | None = None,
) -> list[dict]:
    """Install (or preview) skills published on GitHub via the ``gh skill`` CLI.

    Shells out to ``gh skill install <repo> <name> --agent <agent>`` for each
    requested skill name (or ``gh skill preview <repo> <name>`` when
    ``preview=True``). This is the shared utility packages call programmatically
    to let users grab the skills they ship on GitHub.

    Parameters
    ----------
    repo : str
        The GitHub ``owner/repo`` that publishes the skills (e.g. ``'thorwhalen/skill'``).
    names : str | list[str]
        A single skill name or a list of them. ``gh`` also takes the path of a skill's
        ``SKILL.md`` in the repository (``skills/pdf/SKILL.md``).
    agent : str
        The agent host to install into (default ``'claude-code'``). Ignored for previews.
    preview : bool
        If True, run ``gh skill preview`` instead of ``gh skill install``.
    pin : str | None
        A tag or commit SHA to install, passed as ``gh skill install --pin``, so the
        install is reproducible and ``gh skill update`` leaves it alone. ``None``
        (default) installs the latest. Ignored for previews.
    scope : str | None
        ``'project'`` or ``'user'`` (``'global'`` is accepted as ``'user'``), passed as
        ``gh skill install --scope``. ``None`` (default) leaves it to ``gh``. Ignored
        for previews.

    Returns
    -------
    list[dict]
        One result per name: ``{'name', 'repo', 'argv', 'returncode', 'stdout', 'stderr'}``.

    Raises
    ------
    RuntimeError
        If the GitHub CLI (``gh``) is not installed, or if the ``gh skill``
        extension/command is unavailable — with a message pointing to the
        relevant install docs.

    Example
    -------
    >>> install_from_github('thorwhalen/skill', 'skill-package-setup')  # doctest: +SKIP
    [{'name': 'skill-package-setup', 'repo': 'thorwhalen/skill', ...}]
    """
    if isinstance(names, str):
        names = [names]
    if scope == "global":
        scope = "user"
    if scope not in (None, "project", "user"):
        raise ValueError(f"scope must be 'project' or 'user', got {scope!r}")
    if pin is not None and (inline := [n for n in names if "@" in n]):
        raise ValueError(
            f"pin={pin!r} cannot be combined with an inline @version in {inline}: "
            "use one or the other"
        )

    if shutil.which("gh") is None:
        raise RuntimeError(
            "The GitHub CLI (`gh`) is required to install skills from GitHub, "
            f"but it was not found on your PATH. Install it from {_GH_INSTALL_URL}"
        )

    verb = "preview" if preview else "install"
    results = []
    for name in names:
        argv = ["gh", "skill", verb, repo, name]
        if not preview:
            argv += ["--agent", agent]
            if pin is not None:
                argv += ["--pin", pin]
            if scope is not None:
                argv += ["--scope", scope]
        try:
            proc = subprocess.run(
                argv,
                capture_output=True,
                text=True,
            )
        except FileNotFoundError as e:
            raise RuntimeError(
                "The GitHub CLI (`gh`) is required to install skills from GitHub, "
                f"but it could not be executed. Install it from {_GH_INSTALL_URL}"
            ) from e

        if proc.returncode != 0:
            stderr = proc.stderr or ""
            lower = stderr.lower()
            if "unknown command" in lower or "unknown subcommand" in lower:
                raise RuntimeError(
                    "The `gh skill` command is unavailable (you may need a newer "
                    "GitHub CLI or the skill extension). See "
                    f"{_GH_SKILL_DOCS_URL}\n\n{stderr.strip()}"
                )
            raise RuntimeError(
                f"`{' '.join(argv)}` failed (exit {proc.returncode}):\n{stderr.strip()}"
            )

        results.append(
            {
                "name": name,
                "repo": repo,
                "argv": argv,
                "returncode": proc.returncode,
                "stdout": proc.stdout,
                "stderr": proc.stderr,
            }
        )

    return results


# ---------------------------------------------------------------------------
# Link/copy helpers
# ---------------------------------------------------------------------------


def _check_existing(target: Path) -> str:
    """Classify what currently exists at ``target``.

    Returns one of: ``'none'``, ``'our_symlink'``, ``'foreign_symlink'``,
    ``'directory'``, ``'file'``.

    >>> _check_existing(Path('/nonexistent/path/abc'))
    'none'
    """
    if not target.exists() and not target.is_symlink():
        return "none"
    if target.is_symlink():
        # Check if it points into our skills dir
        link_target = str(target.resolve())
        from skill.config import skills_dir

        if str(skills_dir()) in link_target:
            return "our_symlink"
        return "foreign_symlink"
    if target.is_dir():
        return "directory"
    return "file"


#: Written into every copy :func:`_create_link` makes: the skill's key and name, and a
#: digest of the copy as installed. A later install or uninstall recognises its own copy
#: by it (even after the source changed) and refuses to replace one edited since. It
#: holds no path, so a committed skills folder does not leak one.
INSTALL_MARKER = _INSTALL_MARKER


def _is_link(path: Path) -> bool:
    """A symlink, or a Windows directory junction (which ``is_symlink`` misses)."""
    return path.is_symlink() or bool(
        getattr(os.path, "isjunction", None) and os.path.isjunction(path)
    )


def _same_tree(a: Path, b: Path) -> bool:
    """Whether two folders hold the same files with the same bytes (noise ignored)."""
    fa, fb = tree_files(a), tree_files(b)
    if fa.keys() != fb.keys():
        return False
    return all(file_digest(fa[k]) == file_digest(fb[k]) for k in sorted(fa))


def _read_marker(dest: Path) -> dict | None:
    import json

    try:
        data = json.loads((dest / INSTALL_MARKER).read_text())
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _write_marker(
    dest: Path, *, key: str | None, name: str, package: str | None = None
) -> None:
    import json
    import stat

    # A copy keeps the source's modes: a read-only source gives a read-only folder.
    dest.chmod(dest.stat().st_mode | stat.S_IWUSR | stat.S_IXUSR | stat.S_IRUSR)
    marker = {"key": key, "name": name, "digest": files_digest(tree_files(dest))}
    if package is not None:  # by which skill.bundled knows its own copies
        marker["package"] = package
    (dest / INSTALL_MARKER).write_text(json.dumps(marker, indent=2) + "\n")


def _is_current(dest: Path, source: Path, *, copy: bool = False) -> bool:
    """True when ``dest`` already serves ``source`` as it is now, in a form that does:
    a link to it (unless a copy was asked for), or a copy of its whole skill tree
    (every file, not only its ``SKILL.md``).

    >>> _is_current(Path('/nonexistent/a'), Path('/nonexistent/b'))
    False
    """
    try:
        if _is_link(dest):
            return not copy and dest.resolve() == source.resolve()
        if dest.is_dir() and source.is_dir():
            return (source / "SKILL.md").is_file() and _same_tree(dest, source)
    except OSError:
        return False
    return False


def _is_install_of(
    dest: Path, source: Path, *, key: str | None = None, name: str | None = None
) -> bool:
    """True when ``dest`` is an installation of ``source`` this package may replace or
    remove without ``force``.

    That is: a link to ``source``; a copy carrying the marker :func:`_create_link`
    writes, for this ``key`` (or, without a key, this skill ``name``), not edited since
    it was installed (recognised even after the source changed); or an unmarked copy of
    ``source``'s whole current tree (unless a layer was rendered there: ``skill.layer``
    keeps its sources in that folder). Several hosts share one folder (``.agents/skills``),
    and a skill installed for one of them in an earlier call must be recognised, not
    refused or deleted as foreign; a folder holding someone's edits is never ours.

    >>> _is_install_of(Path('/nonexistent/a'), Path('/nonexistent/b'))
    False
    """
    try:
        if _is_link(dest):
            return dest.resolve() == source.resolve()
        if dest.is_dir():
            marker = _read_marker(dest)
            if marker is None:
                if (dest / LAYER_MARKER).is_file():
                    return False  # a layer's own folder, not a copy: never ours
                return _is_current(dest, source) and not _has_additions(dest, source)
            packages = (marker.get("package"), _package_of(source))
            same_skill = (
                marker.get("key") == key
                if key is not None
                else marker.get("key") is None
                and marker.get("name") == name
                and (None in packages or packages[0] == packages[1])
            )
            return (
                same_skill
                and marker.get("digest") == files_digest(tree_files(dest))
                and not _has_additions(dest, source)
            )
    except OSError:
        return False
    return False


def _remove_tree(path: Path) -> None:
    """Remove a file, a link (or junction) or a folder, read-only content included."""
    import stat

    def make_writable_and_retry(func, p, _exc):
        os.chmod(p, stat.S_IWUSR | stat.S_IRUSR | stat.S_IXUSR)
        parent = os.path.dirname(p)
        os.chmod(parent, os.stat(parent).st_mode | stat.S_IWUSR)
        func(p)

    if _is_link(path):
        try:
            path.unlink()
        except OSError:
            os.rmdir(path)  # a junction on Windows
    elif path.is_dir():
        if sys.version_info >= (3, 12):
            shutil.rmtree(path, onexc=make_writable_and_retry)
        else:  # pragma: no cover - older interpreters
            shutil.rmtree(path, onerror=make_writable_and_retry)
    elif path.exists():
        path.unlink()


def _overlaps(a: Path, b: Path) -> bool:
    ra, rb = a.resolve(), b.resolve()
    return ra == rb or ra in rb.parents or rb in ra.parents


def _rules_file_origin(key: str | None, name: str) -> str:
    """What the stamp of a rules file says to change instead of the file. Installed files
    are known by this sentence, so its wording is a format: do not reword it."""
    skill = ParsedKey.from_string(key) if key else name
    return f"change the skill {skill} and install it again"


def _rules_text(content: str) -> str:
    """``content`` with plain line ends and one at the end, as it is written and compared.

    >>> _rules_text('a\\r\\nb')
    'a\\nb\\n'
    """
    return _plain_line_ends(content).rstrip("\n") + "\n"


def _plain_line_ends(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n")


def _translated(skill: Skill, format: str) -> str | None:
    """``skill`` in ``format``, without the notices of what is lost; None if it cannot be."""
    translator = translators.get(format)
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            return None if translator is None else translator(skill)
    except Exception:  # any registered translator: then nothing is known of the text
        return None


def _rules_text_state(
    text: str, skill: Skill, *, target: AgentTarget, key: str | None
) -> str:
    """What ``text``, a rules file or a skill's section of a shared one, is to ``skill``.

    ``"ours"`` (written by :func:`install` for the same ``key`` and not edited since, or
    without a stamp the very text it would write for ``target``), ``"edited"`` (ours,
    changed since), ``"other"`` (written by it for another skill) or ``"foreign"``.
    """
    line = mark_pattern(RULES_FILE_MARKER).search(text)
    if line is not None and not text[_front_matter_end(text) : line.start()].strip():
        origin = _rules_file_origin(key, skill.meta.name)
        if not line.group(0).endswith(f"Do not edit: {origin} -->"):
            return "other"
        digest, unstamped = unstamp(text, marker=RULES_FILE_MARKER)
        return "ours" if sha256_text(_rules_text(unstamped)) == digest else "edited"
    expected = _translated(skill, target.format)
    same = expected is not None and _rules_text(text) == _rules_text(expected)
    return "ours" if same else "foreign"


def _rules_file_state(
    dest: Path, skill: Skill, *, target: AgentTarget, key: str | None
) -> str:
    """What the rules file at ``dest``, or the skill's section of it when it is shared, is
    to ``skill``, installed there for ``target``: ``"none"`` (nothing there, or a link
    whose target is gone), ``"broken"`` (its first line is there, and :func:`_section`
    does not know what belongs to it), else what :func:`_rules_text_state` says (``"foreign"`` for a
    file that cannot be read)."""
    if not dest.exists():
        return "none"
    try:
        text = dest.read_bytes().decode(**_SHARED_TEXT)
    except OSError:  # a folder, or closed to us
        return "foreign"
    if target.appends:
        section = _section(text, skill.meta.name)
        if section is None:
            return "broken" if _has_first_line(text, skill.meta.name) else "none"
        text = section[1]
    text = _plain_line_ends(text).encode("utf-8", "replace").decode("utf-8")
    return _rules_text_state(text, skill, target=target, key=key)


#: Why a rules file or a section is not replaced without ``force``, by its state.
_KEPT_BECAUSE = {
    "ours": "is a link",
    "edited": "was edited since it was installed",
    "other": "was installed for another skill of that name",
    "foreign": "does not begin with the mark of this install (a person or an earlier "
    "version wrote it, or something was written above the mark)",
    "broken": "does not have one first and one last line, each alone on its line, so "
    "where it ends is not known",
}


def _stamped(content: str, *, skill: Skill, key: str | None) -> str:
    """``content``, a translated skill, as :func:`install` writes it in Markdown."""
    origin = _rules_file_origin(key, skill.meta.name)
    return stamp(_rules_text(content), marker=RULES_FILE_MARKER, source=origin)


def _write_rules_file(
    dest: Path,
    content: str,
    skill: Skill,
    *,
    target: AgentTarget,
    key: str | None,
    force: bool,
) -> None:
    """Write ``content``, a translated skill, as a rules file of its own at ``dest``,
    stamped as generated when it is Markdown (``.md`` or ``.mdc``).

    A file :func:`install` wrote for the same skill, not edited since, is refreshed. In
    another format, which a registered target may write, there is no stamp to know it by:
    it is refreshed only while the skill has not changed, and needs ``force`` after that.
    Anything else, a link that leads somewhere included, raises ``FileExistsError`` unless
    ``force``; then a link is replaced by the file, never written through. A folder is
    never replaced.
    """
    state = _rules_file_state(dest, skill, target=target, key=key)
    if dest.is_dir() and not _is_link(dest):
        raise FileExistsError(f"A folder is in the way of a rules file: {dest}")
    if state != "none" and not force and (state != "ours" or _is_link(dest)):
        raise FileExistsError(
            f"Target already exists and {_KEPT_BECAUSE[state]}: {dest}. "
            "Use force=True to overwrite."
        )
    markdown = dest.suffix in (".md", ".mdc")
    text = _stamped(content, skill=skill, key=key) if markdown else _rules_text(content)
    data = text.encode("utf-8")  # before anything is removed
    if _is_link(dest):
        _remove_tree(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)


def _how_to_remove(
    path: Path, skill: Skill, *, target_name: str, target: AgentTarget, key: str | None
) -> str:
    """How to be rid of the rules file (or section) at ``path``, for a warning."""
    if key is None or (target.appends and path.is_symlink()):
        known = False  # uninstall takes a key of the store, and edits no file by a link
    else:
        state = _rules_file_state(path, skill, target=target, key=key)
        # (a section is there for this skill's name, whoever wrote it: naming it is enough)
        known = state not in ("other", "broken") and (
            target.appends or state != "foreign"
        )
    if known:
        how = f"agent_targets=[{target_name!r}], scope='project'"
        return f"Remove it with uninstall({key!r}, {how})"
    what = "that section" if target.appends else "it"
    return f"Delete {what} yourself if it is an older copy of this skill"


def _legacy_artifacts(
    host: str, project_dir, skill_name: str
) -> list[tuple[str, AgentTarget, Path]]:
    """Rules files of the skill's name for ``host`` that exist, each with its target's
    name and the target. A shared file that cannot be read is told in a warning."""
    found = []
    for name, t in AGENT_TARGETS.items():
        if not (
            t.needs_translation and t.host_name == host and project_dir is not None
        ):
            continue
        dest = t.format_project_path(project_dir, skill_name)
        try:
            if dest is None or not dest.is_file():
                continue
            if t.appends and not _has_first_line(_read_shared(dest), skill_name):
                continue
        except (OSError, ValueError) as error:
            warnings.warn(
                f"{dest} could not be read, so it may have a section for "
                f"{skill_name!r}, which {host} would load as well: {error}",
                stacklevel=2,
            )
            continue
        found.append((name, t, dest))
    return found


def _create_link(
    source: Path,
    target: Path,
    *,
    copy: bool = False,
    force: bool = False,
    key: str | None = None,
    name: str | None = None,
) -> Path:
    """Create a symlink (or copy) from ``target`` pointing to ``source``.

    An installation that already serves ``source`` as it is now (a link to it, or a
    copy of its whole tree, e.g. made for another host sharing the folder) is kept.
    One this package made (a link to ``source``, or a marked copy of the same ``key``,
    else the same skill ``name``, not edited since) is refreshed. Anything else, such
    as a folder holding someone's edits, raises ``FileExistsError`` unless ``force``;
    a dangling link (its target gone) is replaced, since it holds nothing.
    A copy carries a small marker file (:data:`INSTALL_MARKER`) so it is recognised
    later. The new installation is built next to ``target`` and swapped in, so a
    failure leaves the old one in place. ``target`` may never be ``source`` itself.
    """
    name = name or target.name
    if _check_existing(target) != "none":
        if not _is_link(target) and _overlaps(target, source):
            # Reached through a linked folder (``.claude/skills -> ../skills``): the
            # target is the source itself, or holds it. Never delete it.
            if target.resolve() == source.resolve():
                return target
            raise ValueError(f"{target} overlaps the skill's own source {source}")
        if _is_current(target, source, copy=copy):
            return target  # already there (e.g. another host sharing the folder)
        try:
            dangling = _is_link(target) and not target.exists()  # nothing to lose
        except OSError:  # unreadable: not known to be dangling
            dangling = False
        if not (force or dangling) and not _is_install_of(
            target, source, key=key, name=name
        ):
            real = not _is_link(target)  # of a link, only the link would go
            kept = [h for h in HISTORIES if real and os.path.lexists(target / h)]
            raise FileExistsError(
                f"Target already exists ({_check_existing(target)}): {target}. "
                + (f"It holds a {kept[0]}, which would be lost. " if kept else "")
                + "Use force=True to overwrite."
            )
    target.parent.mkdir(parents=True, exist_ok=True)
    _place(source, target, copy=copy, key=key, name=name)
    return target


def _place(source: Path, target: Path, *, copy: bool, key, name: str) -> None:
    """Build the link or copy beside ``target``, then swap it in (old one kept on failure)."""
    import uuid

    tag = uuid.uuid4().hex[:8]
    fresh = target.parent / f".{target.name}.skill-new-{tag}"
    try:
        if copy and source.is_dir():
            shutil.copytree(source, fresh, ignore=shutil.ignore_patterns(*HISTORIES))
            _write_marker(fresh, key=key, name=name, package=_package_of(source))
        elif copy:
            shutil.copy2(source, fresh)
        else:
            os.symlink(source, fresh)
    except BaseException:
        if fresh.exists() or fresh.is_symlink():
            _remove_tree(fresh)
        raise
    if not (target.exists() or target.is_symlink()):
        os.rename(fresh, target)
        return
    old = target.parent / f".{target.name}.skill-old-{tag}"
    os.rename(target, old)
    try:
        os.rename(fresh, target)
    except BaseException:
        os.rename(old, target)
        _remove_tree(fresh)
        raise
    _remove_tree(old)


# ---------------------------------------------------------------------------
# Install / uninstall
# ---------------------------------------------------------------------------


#: The settings an installer goes by when it is not told, and their values.
_SETTINGS = {
    "default_scope": ("project", "global"),
    "install_method": ("symlink", "copy"),
}


def _setting(config: SkillConfig, name: str) -> str:
    """The value of one of :data:`_SETTINGS` in ``config``, checked.

    >>> _setting(SkillConfig(), "install_method")
    'symlink'
    >>> _setting(SkillConfig(install_method="link"), "install_method")
    Traceback (most recent call last):
    ...
    ValueError: install_method in the skill config must be 'symlink' or 'copy', not 'link'
    """
    value, allowed = getattr(config, name), _SETTINGS[name]
    if value not in allowed:
        values = " or ".join(map(repr, allowed))
        raise ValueError(f"{name} in the skill config must be {values}, not {value!r}")
    return value


def _scope(config: SkillConfig, scope: str | None, *, project_dir) -> str:
    """The scope asked for: ``scope``, else the project when one is named, else the config's."""
    if scope is None:
        named = project_dir is not None
        return "project" if named else _setting(config, "default_scope")
    return scope


def install(
    key: str,
    *,
    agent_targets: list[str] | None = None,
    scope: str | None = None,
    copy: bool | None = None,
    force: bool = False,
    project_dir: Path | str | None = None,
    store: LocalSkillStore | None = None,
) -> dict[str, Path]:
    """Install a skill into one or more agent target directories.

    Returns a dict mapping agent target names to the paths where the skill
    was installed.

    Parameters
    ----------
    key : str
        Canonical skill key (e.g., ``'owner/skill-name'``).
    agent_targets : list[str] | None
        Agent targets to install into. Defaults to config's ``default_agent_targets``.
    scope : str | None
        ``'project'`` or ``'global'``. Defaults to ``'project'`` when ``project_dir`` is
        given, else to config's ``default_scope``.
    copy : bool | None
        Copy (True) or symlink (False). Defaults to config's ``install_method``.
    force : bool
        If True, overwrite existing files/links. Without it, whatever this package did
        not install for the same skill, or was edited since, raises ``FileExistsError``,
        rules files and a skill's section of a shared one (``copilot-instructions``,
        ``gemini-md``) included. So does, once the skill has changed, a file that a
        registered translator writes in another format than Markdown. Not even with it is
        a section replaced whose first or last line is missing (``FileExistsError``).
    project_dir : Path | str | None
        Project root. Auto-detected if None.
    store : LocalSkillStore | None
        Skill store to read from. Uses default if None.
    """
    if store is None:
        store = LocalSkillStore()

    if key not in store:
        raise KeyError(
            f"Skill {key!r} not found in local store. If `skill search` found it, install "
            "it with the `skill gh-install` line shown below it (in Python: "
            "install_from_github(*result.on_github)), or as its url says where there is no "
            "such line. `create` makes a new one."
        )

    skill = store[key]

    # Warn about missing dependencies (non-blocking)
    dep_warnings = check_dependencies(skill, store=store)
    for w in dep_warnings:
        warnings.warn(w, stacklevel=2)

    config = load_config()
    targets = agent_targets or config.default_agent_targets
    scope = _scope(config, scope, project_dir=project_dir)
    copy = _setting(config, "install_method") == "copy" if copy is None else copy

    if scope == "project":
        if project_dir is None:
            project_dir = find_project_root()
        if project_dir is None:
            raise RuntimeError(
                "Could not detect project root. Pass project_dir explicitly "
                "or run from within a project directory."
            )
        project_dir = Path(project_dir)

    return _install_to_targets(
        skill,
        skill.source_path or store._key_to_path(key),
        targets=targets,
        scope=scope,
        project_dir=project_dir,
        copy=copy,
        force=force,
        key=key,
    )


def _install_to_targets(
    skill: Skill,
    source_path: Path,
    *,
    targets: list[str],
    scope: str,
    project_dir: Path | None,
    copy: bool,
    force: bool,
    key: str | None = None,
) -> dict[str, Path]:
    """Install one skill (whose folder is ``source_path``) into each agent target.

    The shared core of :func:`install` (a skill in the local store) and
    :func:`install_from_package` (a skill shipped inside an installed package).
    """
    installed = {}
    for target_name in targets:
        target = AGENT_TARGETS.get(target_name)
        if target is None:
            warnings.warn(f"Unknown agent target: {target_name!r}", stacklevel=2)
            continue

        skill_name = skill.meta.name

        if scope == "project":
            dest = target.format_project_path(project_dir, skill_name)
        else:
            dest = target.format_global_path(skill_name)

        if dest is None:
            warnings.warn(
                f"Agent target {target_name!r} has no {scope} path",
                stacklevel=2,
            )
            continue

        if dest in installed.values():
            # Several hosts share one folder (``.agents/skills``): installed once
            installed[target_name] = dest
            continue

        if target.appends and dest.is_symlink():
            # Typically GEMINI.md -> AGENTS.md: appending would edit the canonical
            warnings.warn(
                f"{dest.name} is a symlink; not appending skill {skill_name!r} "
                f"to it for {target_name!r}",
                stacklevel=2,
            )
            continue

        if target.needs_translation:
            # Write translated content as a file
            translator = translators.get(target.format)
            if translator is None:
                warnings.warn(
                    f"No translator for format {target.format!r}", stacklevel=2
                )
                continue
            content = translator(skill)
            if target.appends:
                # A shared instructions file: the skill is a section of it
                _write_section(
                    dest, content, skill, target=target, key=key, force=force
                )
            else:
                _write_rules_file(
                    dest, content, skill, target=target, key=key, force=force
                )
            installed[target_name] = dest
        else:
            # Symlink/copy the skill directory
            source = source_path
            _create_link(source, dest, copy=copy, force=force, key=key, name=skill_name)
            installed[target_name] = dest
            if scope == "project":
                for old_name, old_target, old in _legacy_artifacts(
                    target.host_name, project_dir, skill_name
                ):
                    how = _how_to_remove(
                        old, skill, target_name=old_name, target=old_target, key=key
                    )
                    warnings.warn(
                        f"{old} is a rules file named {skill_name!r} for "
                        f"{target.host_name}; the host may now load the skill twice. "
                        f"{how}",
                        stacklevel=2,
                    )

    return installed


#: Where a distribution keeps the skills it ships, relative to its import package:
#: ``package-data-skills`` and ``wheel-included-skills`` (the latter copies the
#: repository's top-level ``skills/`` into the wheel at build time).
PACKAGE_SKILLS_SUBPATHS: tuple[tuple[str, ...], ...] = (
    ("data", "skills"),
    ("_skills",),
)


def find_package_skills(distribution: str) -> Path:
    """The folder holding the skills shipped by an installed ``distribution``.

    The import packages come from the distribution's metadata (``top_level.txt``,
    its file list, and its normalised name), never from a folder name, and each
    is located with ``importlib`` so editable installs work too. An editable install
    is also looked up in its project folder (``<project>/skills``), where the
    ``wheel-included-skills`` layout keeps them until a wheel is built, when the
    project's ``pyproject.toml`` maps that folder into the wheel (so it is what the
    published package ships).

    Raises ``LookupError`` if the distribution is not installed or ships no skills.
    """
    import importlib.util
    from importlib import metadata

    try:
        dist = metadata.distribution(distribution)
    except metadata.PackageNotFoundError:
        raise LookupError(f"Distribution {distribution!r} is not installed") from None
    names: list[str] = []
    top_level = dist.read_text("top_level.txt") or ""
    names += top_level.split()
    for f in dist.files or ():
        top = f.parts[0] if len(f.parts) > 1 else ""
        if (
            top
            and not top.endswith((".dist-info", ".egg-info"))
            and top != "__pycache__"
        ):
            names.append(top)
    names.append(distribution.replace("-", "_").lower())

    def candidates() -> Iterator[Path]:
        for name in dict.fromkeys(names):
            try:
                spec = importlib.util.find_spec(name)
            except (ImportError, ValueError):
                continue
            for location in (spec.submodule_search_locations or ()) if spec else ():
                for subpath in PACKAGE_SKILLS_SUBPATHS:
                    yield Path(location, *subpath)
        root = _editable_project_root(dist)
        for subpath in EDITABLE_SKILLS_SUBPATHS if root is not None else ():
            candidate = Path(root, *subpath)
            if _has_skills(candidate, if_closed=True) and _maps_skills_into_wheel(
                root, subpath
            ):
                yield candidate

    if (found := _first_with_skills(candidates)) is not None:
        return found
    raise LookupError(
        f"Distribution {distribution!r} ships no skills (looked for "
        + ", ".join("<pkg>/" + "/".join(p) for p in PACKAGE_SKILLS_SUBPATHS)
        + ", and <project>/"
        + ", <project>/".join("/".join(p) for p in EDITABLE_SKILLS_SUBPATHS)
        + " for an editable install whose pyproject.toml ships it in the wheel)"
    )


#: Where an editable install's skills live, relative to its project root: the
#: ``wheel-included-skills`` recipe maps the repository's top-level ``skills/`` into
#: the package only when a wheel is built, so an editable install reads it in place.
EDITABLE_SKILLS_SUBPATHS: tuple[tuple[str, ...], ...] = (("skills",),)


def _editable_project_root(dist) -> Path | None:
    """The project folder of an editable install (PEP 660 ``direct_url.json``), else None."""
    import json
    from urllib.parse import urlparse
    from urllib.request import url2pathname

    try:
        info = json.loads(dist.read_text("direct_url.json") or "null")
    except ValueError:
        return None
    dir_info = info.get("dir_info") if isinstance(info, dict) else None
    url = info.get("url") if isinstance(info, dict) else None
    if not (isinstance(dir_info, dict) and dir_info.get("editable") is True):
        return None
    if not isinstance(url, str):
        return None
    parsed = urlparse(url)
    if parsed.scheme != "file":
        return None
    path = url2pathname(parsed.path)
    if parsed.netloc and parsed.netloc != "localhost":  # a UNC share on Windows
        path = f"//{parsed.netloc}{path}"
    return Path(path)


def _maps_skills_into_wheel(root: Path, subpath: tuple[str, ...]) -> bool:
    """Whether ``root/pyproject.toml`` ships ``subpath`` inside the wheel (the
    ``wheel-included-skills`` recipe: hatch ``force-include`` or a setuptools
    ``package-dir`` entry), so an editable install's skills are the published ones."""
    try:
        try:
            import tomllib
        except ModuleNotFoundError:  # pragma: no cover - Python 3.10
            import tomli as tomllib
        with open(root / "pyproject.toml", "rb") as f:
            tool = tomllib.load(f).get("tool", {})
    except (OSError, ValueError, ImportError):
        return False
    rel = "/".join(subpath)
    hatch = tool.get("hatch", {}).get("build", {}).get("targets", {}).get("wheel", {})
    force_include = hatch.get("force-include", {}) if isinstance(hatch, dict) else {}
    package_dir = tool.get("setuptools", {}).get("package-dir", {})
    sources = list(force_include) if isinstance(force_include, dict) else []
    sources += list(package_dir.values()) if isinstance(package_dir, dict) else []
    return any(str(src).strip("./").rstrip("/") == rel for src in sources)


def install_from_package(
    distribution: str,
    *,
    agent_targets: list[str] | None = None,
    scope: str | None = None,
    copy: bool | None = None,
    force: bool = False,
    project_dir: Path | str | None = None,
) -> dict[str, dict[str, Path]]:
    """Install the skills shipped by an installed distribution into agent hosts.

    Finds them with :func:`find_package_skills`, validates each (an invalid skill is
    skipped with a warning), and links or copies it to every agent target. Returns
    ``{skill_name: {agent_target: path}}``. Where one cannot be installed for one target,
    all the others are, and then an error says what is installed and what is not:
    ``FileExistsError`` when something that needs ``force`` is in the way of one, else
    ``OSError`` or ``ValueError`` (it does not fit there). ``agent_targets``, ``scope`` and ``copy``
    default to the config, as in :func:`install`.
    """
    source = find_package_skills(distribution)
    config = load_config()
    targets = agent_targets or config.default_agent_targets
    scope = _scope(config, scope, project_dir=project_dir)
    copy = _setting(config, "install_method") == "copy" if copy is None else copy
    if scope == "project":
        project_dir = Path(project_dir) if project_dir else find_project_root()
        if project_dir is None:
            raise RuntimeError(
                "Could not detect project root. Pass project_dir explicitly "
                "or run from within a project directory."
            )
    installed: dict[str, dict[str, Path]] = {}
    failed: list[tuple[str, Exception]] = []
    for name, skill_dir in _iter_skill_dirs(source):
        skill, unreadable = _load_skill(skill_dir)
        issues = [unreadable] if skill is None else _validate_skill(skill)
        if issues:
            warnings.warn(
                f"Skipping invalid skill {name!r} at {skill_dir}: " + "; ".join(issues),
                stacklevel=2,
            )
            continue
        installed[name] = {}
        for target in dict.fromkeys(targets):
            try:
                installed[name] |= _install_to_targets(
                    skill,
                    skill_dir,
                    targets=[target],
                    scope=scope,
                    project_dir=project_dir,
                    copy=copy,
                    force=force,
                )
            except (OSError, ValueError) as error:
                failed.append((f"{name} for {target}", error))
    if failed:
        done = [f"{name} for {', '.join(at)}" for name, at in installed.items() if at]
        lines = [f"Not installed: {what}: {error}" for what, error in failed]
        lines.append(f"Installed: {'; '.join(done) or 'nothing'}.")
        for kind in (FileExistsError, OSError, ValueError):
            if any(isinstance(error, kind) for _, error in failed):
                raise kind("\n".join(lines))
    return installed


def _section_marks(skill_name: str) -> tuple[str, str]:
    """The first and the last line of a skill's section of a shared rules file."""
    return f"<!-- skill:{skill_name} -->", f"<!-- /skill:{skill_name} -->"


#: A first or last line of any skill's section: such a mark counts only alone on its line,
#: since a text may well speak of one.
_MARK_LINE = re.compile(
    r"^\ufeff?[ \t]*(?P<mark><!-- /?skill:[^\r\n]+? -->)(?=[ \t]*\r?$)", re.MULTILINE
)


def _find_mark(text: str, mark: str, start: int = 0) -> tuple[int, int] | None:
    """Where ``mark`` stands alone on a line of ``text``, from ``start`` on."""
    found = (m.span("mark") for m in _MARK_LINE.finditer(text) if m["mark"] == mark)
    return next((span for span in found if span[0] >= start), None)


def _has_first_line(text: str, skill_name: str) -> bool:
    return _find_mark(text, _section_marks(skill_name)[0]) is not None


def _section(text: str, skill_name: str) -> tuple[str, str, str] | None:
    """``text`` cut in what stands before the section of ``skill_name``, what is between
    its first and last line, and what stands after it; None when it has not both lines, or
    a second first line between them, so that what belongs to the section is not known.

    >>> _section("mine\\n<!-- skill:a -->\\nx\\n<!-- /skill:a -->\\n", "a")
    ('mine\\n', 'x\\n', '\\n')
    """
    first, last = _section_marks(skill_name)
    opened = _find_mark(text, first)
    closed = opened and _find_mark(text, last, opened[1])
    if not closed or _find_mark(text[: closed[0]], first, opened[1]):
        return None
    body = text[opened[1] : closed[0]].partition("\n")[2]  # (past the end of that line)
    return text[: opened[0]], body, text[closed[1] :]


#: A shared file is somebody's own: line ends, and bytes that are no UTF-8, are written
#: back as they were.
_SHARED_TEXT = {"encoding": "utf-8", "errors": "surrogateescape"}
_UTF16_MARKS = ("\udcff\udcfe", "\udcfe\udcff")


def _read_shared(path: Path) -> str:
    """The text of a shared rules file; ``ValueError`` for UTF-16, which some Windows
    tools write (each letter of plain text is there two bytes, one of them zero), and in
    which a section cannot be written."""
    text = path.read_bytes().decode(**_SHARED_TEXT)
    if "\0" in text[:2] or text.startswith(_UTF16_MARKS):
        raise ValueError(f"{path} is UTF-16 text: save it as UTF-8 first")
    return text


def _line_end(text: str) -> str:
    """The line end of ``text``, by its first line; the system's own when it has none.

    >>> _line_end("a\\r\\nb\\n"), _line_end("a\\n")
    ('\\r\\n', '\\n')
    """
    first_line, found, _ = text.partition("\n")
    if not found:
        return os.linesep
    return "\r\n" if first_line.endswith("\r") else "\n"


def _write_section(
    path: Path,
    content: str,
    skill: Skill,
    *,
    target: AgentTarget,
    key: str | None,
    force: bool,
) -> None:
    """Write ``content``, a translated skill, as the skill's section of the shared file at
    ``path``: where that section stands, else at the end. It is stamped as a rules file of
    its own is, and one that is not ours or was edited raises ``FileExistsError`` unless
    ``force``. So does, ``force`` or not, one that lost its last line: where it ends, and
    what follows is somebody's own, is not known. A skill whose text has such a line, of its
    own section or of another skill's, raises ``ValueError``."""
    text = _read_shared(path) if path.exists() else ""
    first, last = _section_marks(skill.meta.name)
    state = _rules_file_state(path, skill, target=target, key=key)
    if state == "broken" or (state not in ("none", "ours") and not force):
        remedy = (
            f"Put {last} back where it ends, or remove what is left of it."
            if state == "broken"
            else "Use force=True to overwrite it."
        )
        raise FileExistsError(
            f"The section {first} of {path} {_KEPT_BECAUSE[state]}. {remedy}"
        )
    if quoted := _MARK_LINE.search(content):
        raise ValueError(
            f"The skill {skill.meta.name!r} quotes a line {quoted['mark']}, so it cannot "
            f"be a section of {path}: install it for {target.host_name!r} instead"
        )
    eol = _line_end(text)
    if state == "none":
        before, after = text.rstrip() + eol * 2 if text.strip() else "", eol
    else:
        before, _, after = _section(text, skill.meta.name)
    section = f"{first}\n{_stamped(content, skill=skill, key=key)}{last}"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(
        (before + section.replace("\n", eol) + after).encode(**_SHARED_TEXT)
    )


def uninstall(
    key: str,
    *,
    agent_targets: list[str] | None = None,
    scope: str | None = None,
    project_dir: Path | str | None = None,
    store: LocalSkillStore | None = None,
) -> dict[str, Path]:
    """Remove a skill's installation from agent target directories.

    Returns a dict mapping agent target names to the paths that were removed.
    ``agent_targets`` and ``scope`` default to the config, as in :func:`install`.

    Hosts that share a folder (Codex, Cursor, Copilot, Gemini CLI and Cline all read
    ``<project>/.agents/skills``) share one installation, so removing it for one of
    them removes it for all (a warning names the others). Only an installation of this
    skill (a link to it or a copy of it) is removed; anything else at that path, such
    as a skill of the same name written by hand or by another installer, is left alone
    with a warning. So is a copied folder edited since it was installed; a rules file
    this package wrote goes with its edits when its own target (``cursor-rules``) is named.
    So does the section of the skill's name in a shared file (``gemini-md``), whoever wrote
    it, unless it was installed for another skill or its first or last line is missing.
    """
    if store is None:
        store = LocalSkillStore()

    if key not in store:
        raise KeyError(f"Skill {key!r} not found in local store.")

    skill = store[key]
    config = load_config()
    targets = agent_targets or config.default_agent_targets
    scope = _scope(config, scope, project_dir=project_dir)

    if scope == "project":
        if project_dir is None:
            project_dir = find_project_root()
        if project_dir is None:
            raise RuntimeError("Could not detect project root.")
        project_dir = Path(project_dir)

    removed = {}
    for target_name in targets:
        target = AGENT_TARGETS.get(target_name)
        if target is None:
            continue

        skill_name = skill.meta.name
        if scope == "project":
            dest = target.format_project_path(project_dir, skill_name)
        else:
            dest = target.format_global_path(skill_name)

        if dest is None:
            continue

        if target.appends:
            # A shared instructions file: remove only the skill's section, never the
            # file, and never through a symlink (GEMINI.md -> AGENTS.md)
            if dest.is_symlink():
                warnings.warn(
                    f"{dest.name} is a symlink; not editing it for {target_name!r}",
                    stacklevel=2,
                )
                continue
            if not dest.is_file():
                continue
            state = _rules_file_state(dest, skill, target=target, key=key)
            kept = {
                "other": f"is not an installation of {key!r}",
                "broken": _KEPT_BECAUSE["broken"],
            }.get(state)
            try:
                if state != "none" and not kept:
                    _remove_section(dest, skill_name)
                    removed[target_name] = dest
            except (OSError, ValueError) as error:
                kept = f"could not be removed: {error}"
            if kept:
                warnings.warn(
                    f"The section {skill_name!r} of {dest} {kept}; leaving it alone "
                    "(delete it yourself if it is an older copy of this skill)",
                    stacklevel=2,
                )
        elif dest in removed.values():
            removed[target_name] = dest  # a shared folder, already removed in this call
        elif dest.exists() or dest.is_symlink():
            source = skill.source_path or store._key_to_path(key)
            if target.needs_translation:
                state = _rules_file_state(dest, skill, target=target, key=key)
                ours = state in ("ours", "edited")  # named explicitly: edits go too
            else:
                ours = _is_install_of(dest, source, key=key, name=skill_name)
            if not ours:
                warnings.warn(
                    f"{dest} is not an installation of {key!r}; leaving it alone "
                    f"(delete it yourself if it is an older copy of this skill)",
                    stacklevel=2,
                )
                continue
            sharing = sorted(
                n
                for n, t in AGENT_TARGETS.items()
                if n not in targets
                and not t.needs_translation
                and (
                    t.format_project_path(project_dir, skill_name)
                    if scope == "project"
                    else t.format_global_path(skill_name)
                )
                == dest
            )
            if sharing:
                warnings.warn(
                    f"{dest} is shared: removing it also removes {skill_name!r} for "
                    f"{', '.join(sharing)}",
                    stacklevel=2,
                )
            _remove_tree(dest)
            removed[target_name] = dest

        if scope == "project" and not target.needs_translation:
            removed.update(
                _remove_legacy_artifacts(
                    skill,
                    target.host_name,
                    project_dir,
                    key,
                    skip=set(targets) | set(removed),
                )
            )

    return removed


def _remove_legacy_artifacts(
    skill: Skill, host: str, project_dir: Path, key: str, *, skip: set
) -> dict[str, Path]:
    """Remove the rules-file installs an earlier version wrote for ``host``, when ours.

    Ours means: a file, or a section of a shared one, that this package wrote for the
    skill and nobody edited since. Anything else is left with a warning that says how to
    remove it.
    """
    removed = {}
    skill_name = skill.meta.name
    for name, target, path in _legacy_artifacts(host, project_dir, skill_name):
        if name in skip:
            continue
        if target.appends and path.is_symlink():
            continue  # never edit through a link (GEMINI.md -> AGENTS.md)
        if _rules_file_state(path, skill, target=target, key=key) == "ours":
            try:
                if target.appends:
                    _remove_section(path, skill_name)
                else:
                    path.unlink()
                removed[name] = path
            except OSError as error:
                warnings.warn(
                    f"{skill_name!r} could not be removed from {path}: {error}",
                    stacklevel=3,
                )
        else:
            how = _how_to_remove(path, skill, target_name=name, target=target, key=key)
            warnings.warn(
                f"{path} is a rules file named {skill_name!r} for {host} that differs "
                f"from this skill, so it is kept. {how}",
                stacklevel=3,
            )
    return removed


# ---------------------------------------------------------------------------
# Link skills from a source directory
# ---------------------------------------------------------------------------

_SKILL_MARKER = "SKILL.md"


def _has_skills(directory: Path, *, if_closed: bool = False) -> bool:
    """Return True if ``directory`` contains at least one skill subdirectory.

    One that may not be looked at counts as ``if_closed``: give True for a folder that
    holds skills by convention, so that whoever reads them says why they are skipped.
    """
    if not directory.is_dir():
        return False

    def is_skill(child: Path) -> bool:
        try:
            (child / _SKILL_MARKER).stat()
        except (FileNotFoundError, NotADirectoryError):
            return False
        except OSError:
            return if_closed
        return True

    return any(map(is_skill, directory.iterdir()))


def _first_with_skills(folders: Callable[[], Iterable[Path]]) -> Path | None:
    """The first of ``folders()`` with a skill that can be read, else the first with a closed folder, which is then reported."""
    for if_closed in (False, True):
        for folder in folders():
            if _has_skills(folder, if_closed=if_closed):
                return folder
    return None


def _resolve_skills_source(source: Path) -> Path:
    """Find the actual skills directory given a path that might be a project root.

    Resolution order:

    1. If ``source`` itself contains skill subdirectories, use it directly.
    2. If ``source/skills`` exists and contains skills, use that. This is the
       canonical, cross-agent layout that ``gh skill``/``npx skills`` discover,
       so it takes precedence over the others when present.
    3. If ``source/.claude/skills`` exists and contains skills, use that.
    4. If ``source/{pkg}/data/skills`` exists for some package ``pkg`` (detected
       via ``pyproject.toml``), use that.
    5. Fall back to ``source`` as-is (will yield nothing if no skills found).
    """
    # 1. Direct: source already contains skill subdirs
    if _has_skills(source):
        return source

    def conventional() -> Iterator[Path]:
        # 2. Canonical top-level skills/ (gh skill / npx skills layout)
        yield source / "skills"
        # 3. .claude/skills convention
        yield source / ".claude" / "skills"
        # 4. {pkg}/data/skills convention (Python projects)
        if (source / "pyproject.toml").exists():
            # Infer package name from the directory name (common convention)
            yield source / source.name.replace("-", "_") / "data" / "skills"

    return _first_with_skills(conventional) or source


def _iter_skill_dirs(source: Path):
    """Yield ``(name, path)`` for each skill directory found under ``source``.

    A skill directory is any immediate subdirectory containing a ``SKILL.md``.
    """
    if not source.is_dir():
        raise NotADirectoryError(f"Not a directory: {source}")
    for child in sorted(source.iterdir()):
        if _has_skill_md(child):
            yield child.name, child


# ---------------------------------------------------------------------------
# Target validation
# ---------------------------------------------------------------------------


def _known_target_parents() -> set[Path]:
    """Return the set of resolved parent directories for all known agent targets.

    Only user-level (global) paths are read: for example ``~/.claude/skills`` for
    claude-code and ``~/.cursor/skills`` for cursor.
    """
    parents = set()
    home = str(Path.home())
    for target in AGENT_TARGETS.values():
        if target.global_path is not None:
            # Format with a dummy name, then take the parent
            p = Path(target.global_path.format(home=home, name="_dummy"))
            parents.add(p.parent)
    return parents


def _is_recognized_target(target_path: Path) -> bool:
    """Check whether ``target_path`` is a recognized skills target directory.

    Recognized if:
    - It matches a known agent target parent directory (e.g. ~/.claude/skills).
    - It already contains at least one skill subdirectory (existing skills dir).
    - It is empty or does not yet exist (fresh target — allow it).
    """
    resolved = target_path.resolve()

    # Known agent target directories
    if resolved in _known_target_parents():
        return True

    # Doesn't exist yet or is empty — safe to create into
    if not resolved.exists():
        return True
    if resolved.is_dir() and not any(resolved.iterdir()):
        return True

    # Already contains skills — it's a skills directory
    if _has_skills(resolved):
        return True

    return False


def link_skills(
    source: str,
    *,
    target: str = "",
    copy: bool | None = None,
    force: bool = False,
) -> dict[str, Path]:
    """Symlink (or copy) every skill found under ``source`` into ``target``.

    ``source`` can be a skills directory directly, a project root (will look
    for ``.claude/skills/`` or ``{pkg}/data/skills/``), or any directory
    containing skill subdirectories (each with a ``SKILL.md``).

    Each candidate skill is validated before linking. Skills with validation
    errors are skipped and a warning is emitted.

    The ``target`` directory is checked against known agent target directories.
    If it doesn't match a recognized target, a ``ValueError`` is raised (unless
    it's empty or already contains skills).

    Returns a dict mapping skill names to their installed paths.

    Parameters
    ----------
    source : str
        A skills directory, or a project root containing skills.
    target : str
        Destination directory. Defaults to ``~/.claude/skills``.
    copy : bool | None
        Copy (True) or symlink (False). Defaults to config's ``install_method``.
    force : bool
        If True, overwrite existing files/links at the destination.
    """
    source_path = _resolve_skills_source(Path(source).resolve())
    if target:
        target_path = Path(target).expanduser().resolve()
    else:
        target_path = Path.home() / ".claude" / "skills"

    if not _is_recognized_target(target_path):
        raise ValueError(
            f"Target directory {target_path} is not a recognized skills "
            f"target. Known targets: "
            f"{', '.join(str(p) for p in sorted(_known_target_parents()))}. "
            f"The target must be a known agent skills directory, an empty "
            f"directory, or a directory already containing skills."
        )

    if copy is None:
        copy = _setting(load_config(), "install_method") == "copy"
    installed = {}
    for name, skill_dir in _iter_skill_dirs(source_path):
        skill, unreadable = _load_skill(skill_dir)
        issues = [unreadable] if skill is None else _validate_skill(skill)
        if issues:
            warnings.warn(
                f"Skipping invalid skill {name!r} at {skill_dir}: " + "; ".join(issues),
                stacklevel=2,
            )
            continue
        dest = target_path / name
        _create_link(skill_dir, dest, copy=copy, force=force, name=name)
        installed[name] = dest

    return installed


def _remove_section(path: Path, skill_name: str) -> None:
    """Remove a skill's section, which must be there, from a shared rules file."""
    text = _read_shared(path)
    before, _, after = _section(text, skill_name)
    left = (before + after).strip("\r\n")  # (not the indent of somebody's first line)
    left = left + _line_end(text) if left.strip() else ""
    path.write_bytes(left.encode(**_SHARED_TEXT))
