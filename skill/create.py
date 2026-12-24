"""Skill scaffolding, validation, and creation."""

from collections.abc import Callable
from pathlib import Path

from skill.base import (
    Skill,
    SkillMeta,
    _has_skill_md,
    _load_skill,
    parse_frontmatter,
)
from skill.stores import LocalSkillStore
from skill.util import ParsedKey
from skill.base import split_frontmatter
from skill.profiles import check_profile, check_yaml_safety
from skill.registry import Registry


# ---------------------------------------------------------------------------
# Validator registry
# ---------------------------------------------------------------------------

validators: Registry[Callable[[Skill], list[str]]] = Registry("validators")
"""Registry of validation rules. Each validator is a ``(Skill) -> list[str]``
callable that returns a list of issue strings (empty = pass)."""


def _validate_required_fields(skill: Skill) -> list[str]:
    """Check that name and description are present.

    >>> from skill.base import SkillMeta
    >>> _validate_required_fields(Skill(meta=SkillMeta(name='', description='x'), body='y'))
    ["Missing or empty 'name' in frontmatter"]
    """
    issues = []
    if not skill.meta.name:
        issues.append("Missing or empty 'name' in frontmatter")
    if not skill.meta.description:
        issues.append("Missing or empty 'description' in frontmatter")
    return issues


validators.register("required_fields", _validate_required_fields)


def _validate_body(skill: Skill) -> list[str]:
    """Check that body is not empty.

    >>> from skill.base import SkillMeta
    >>> _validate_body(Skill(meta=SkillMeta(name='x', description='y'), body='  '))
    ['Skill body is empty']
    """
    if not skill.body.strip():
        return ["Skill body is empty"]
    return []


validators.register("body", _validate_body)


def _validate_name_format(skill: Skill) -> list[str]:
    """Check that name matches the spec: ``^[a-z0-9]+(-[a-z0-9]+)*$``.

    >>> from skill.base import SkillMeta
    >>> _validate_name_format(Skill(meta=SkillMeta(name='BadName', description='x'), body='y'))
    ["Invalid name: 'BadName'. Must be lowercase alphanumeric with hyphens."]
    """
    if not skill.meta.name:
        return []  # Handled by required_fields validator
    if not _is_valid_name(skill.meta.name):
        return [
            f"Invalid name: {skill.meta.name!r}. "
            "Must be lowercase alphanumeric with hyphens."
        ]
    return []


validators.register("name_format", _validate_name_format)


def _validate_lengths(skill: Skill) -> list[str]:
    """Check name and description length limits.

    >>> from skill.base import SkillMeta
    >>> _validate_lengths(Skill(meta=SkillMeta(name='x' * 65, description='y'), body='z'))
    ['Name exceeds 64 characters (65)']
    """
    issues = []
    if len(skill.meta.name) > 64:
        issues.append(f"Name exceeds 64 characters ({len(skill.meta.name)})")
    if len(skill.meta.description) > 1024:
        issues.append(
            f"Description exceeds 1024 characters ({len(skill.meta.description)})"
        )
    return issues


validators.register("lengths", _validate_lengths)


def _validate_dependencies(skill: Skill) -> list[str]:
    """Check if declared dependencies are installed locally.

    >>> from skill.base import SkillMeta
    >>> _validate_dependencies(Skill(meta=SkillMeta(name='x', description='y'), body='z'))
    []
    """
    return check_dependencies(skill)


validators.register("dependencies", _validate_dependencies)


def _validate_layer_conventions(skill: Skill) -> list[str]:
    """In a skill that is a layer core (its ``## Extension points`` section holds a table),
    rule IDs (``**TR-3**``) are unique and the table has the ``key | default | meaning``
    shape, and no ``|`` row there stands outside a table: what a layer addresses the core
    by (:mod:`skill.overlay`). Other skills are not checked.

    >>> from skill.base import SkillMeta
    >>> _validate_layer_conventions(Skill(meta=SkillMeta(name='x', description='y'),
    ...     body='- **TR-1** a\\n- **TR-1** b\\n'))
    []
    """
    from skill.overlay import convention_problems

    return convention_problems(skill.body or "")


validators.register("layer_conventions", _validate_layer_conventions)


# ---------------------------------------------------------------------------
# Template
# ---------------------------------------------------------------------------

_TEMPLATE_BODY = """\
# {name}

{description}

## Usage

<!-- Describe how this skill should be used -->

## Instructions

<!-- Add your skill instructions here -->
"""


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def create(
    name: str,
    *,
    description: str = "",
    body: str = "",
    owner: str = "_local",
    store: LocalSkillStore | None = None,
) -> Skill:
    """Create a new skill and store it locally; ``FileExistsError`` if the store has it.

    >>> import tempfile
    >>> from pathlib import Path
    >>> store = LocalSkillStore(root=Path(tempfile.mkdtemp()))
    >>> s = create('my-skill', description='Does things', store=store)
    >>> s.meta.name
    'my-skill'
    >>> '_local/my-skill' in store
    True
    >>> create('my-skill', store=store)
    Traceback (most recent call last):
    ...
    FileExistsError: _local/my-skill exists already; `skill show _local/my-skill` prints its folder: edit its SKILL.md there, or move the folder away
    """
    if store is None:
        store = LocalSkillStore()
    key = str(ParsedKey(owner=owner, name=name))
    if key in store:
        raise FileExistsError(
            f"{key} exists already; `skill show {key}` prints its folder: "
            "edit its SKILL.md there, or move the folder away"
        )
    if not body:
        body = _TEMPLATE_BODY.format(name=name, description=description)
    meta = SkillMeta(name=name, description=description)
    skill = Skill(meta=meta, body=body)
    store[key] = skill
    return skill


def scaffold(
    name: str,
    *,
    description: str | None = None,
    path: Path | None = None,
) -> Path:
    """Generate a new skill folder with boilerplate SKILL.md.

    A folder that has a SKILL.md already is left as it is: ``FileExistsError``.

    >>> import tempfile
    >>> p = scaffold('demo-skill', path=Path(tempfile.mkdtemp()) / 'demo-skill')
    >>> (p / 'SKILL.md').exists()
    True
    """
    if path is None:
        path = Path.cwd() / name
    if (path / "SKILL.md").exists() or (path / "SKILL.md").is_symlink():
        raise FileExistsError(
            f"{path} has a SKILL.md already: edit it, or move it away"
        )
    desc = description or f"A skill for {name}"
    body = _TEMPLATE_BODY.format(name=name, description=desc)
    skill = Skill(meta=SkillMeta(name=name, description=desc), body=body)
    skill.write_to(path)
    # Create optional resource subdirectories
    (path / "scripts").mkdir(exist_ok=True)
    (path / "references").mkdir(exist_ok=True)
    return path


def validate(path_or_key: str, *, profile: str = "spec") -> list[str]:
    """Validate a skill, returning a list of issue strings (empty = valid).

    Runs all registered validators. Accepts a filesystem path to a skill
    directory, or a canonical key to look up in the local store.

    ``profile`` adds the checks of one host (``'spec'``, the open spec, is the
    default; ``'portable'``: spec keys only and a 200-character description;
    ``'claude-code'``; see :mod:`skill.profiles`). For a skill given as a
    directory, unquoted frontmatter values that YAML would misread are also
    reported, whatever the profile.

    >>> import tempfile
    >>> from skill.base import Skill, SkillMeta
    >>> d = Path(tempfile.mkdtemp()) / 'test'
    >>> Skill(meta=SkillMeta(name='test', description='OK'), body='body').write_to(d)
    >>> validate(str(d))
    []
    >>> d2 = Path(tempfile.mkdtemp()) / 'bad'
    >>> Skill(meta=SkillMeta(name='', description=''), body='').write_to(d2)
    >>> issues = validate(str(d2))
    >>> any('name' in i for i in issues)
    True
    """
    # Resolve path or key to a Skill
    path = Path(path_or_key)
    if path.is_dir():
        skill_md = path / "SKILL.md"
        if not _has_skill_md(path):
            return [f"Missing SKILL.md in {path}"]
        skill, unreadable = _load_skill(path)
        try:
            parts = split_frontmatter(skill_md.read_text(encoding="utf-8").lstrip())
        except (OSError, ValueError):  # the reason is in ``unreadable``
            parts = None
        unsafe = check_yaml_safety(parts[0] if parts else "")
        if skill is None:  # often the very thing check_yaml_safety names
            return unsafe + [unreadable]
        return _validate_skill(skill, profile=profile) + unsafe
    else:
        store = LocalSkillStore()
        path = store._key_to_path(path_or_key)
        if not _has_skill_md(path):
            return [f"Not a valid path or skill key: {path_or_key}"]
        skill, unreadable = _load_skill(path)
        if skill is None:
            return [unreadable]

    return _validate_skill(skill, profile=profile)


def _validate_skill(skill: Skill, *, profile: str = "spec") -> list[str]:
    """Run all registered validators, then the host ``profile``'s checks, on a Skill."""
    issues = []
    for validator in validators.values():
        issues.extend(validator(skill))
    issues.extend(
        check_profile(
            keys=skill.meta.to_dict(),
            description=skill.meta.description,
            profile=profile,
        )
    )
    return issues


def check_dependencies(
    skill: Skill, *, store: LocalSkillStore | None = None
) -> list[str]:
    """Check if a skill's declared dependencies are installed.

    Looks for ``metadata.dependencies`` (a list of canonical skill keys).
    Returns a list of warning strings for missing dependencies (empty = all satisfied).

    >>> from skill.base import SkillMeta
    >>> s = Skill(meta=SkillMeta(name='x', description='y', metadata={'dependencies': ['alice/foo']}), body='z')
    >>> warnings = check_dependencies(s)
    >>> any('alice/foo' in w for w in warnings)
    True
    """
    deps = skill.meta.metadata.get("dependencies")
    if not deps:
        return []
    if isinstance(deps, str):
        deps = [deps]
    if not isinstance(deps, list):
        return []

    if store is None:
        store = LocalSkillStore()

    missing, no_keys = [], []
    for dep in deps:
        try:
            if ParsedKey.from_string(dep) and dep not in store:
                missing.append(dep)
        except OSError:  # in a folder that may not be opened, or no name of a file
            missing.append(dep)
        except (AttributeError, TypeError, ValueError):  # a number, a URL...
            no_keys.append(str(dep))
    issues = [f"Missing dependencies: {', '.join(missing)}"] if missing else []
    if no_keys:
        issues.append(f"Dependencies that are not skill keys: {', '.join(no_keys)}")
    return issues


def _is_valid_name(name: str) -> bool:
    """Check if a skill name matches the spec: ``^[a-z0-9]+(-[a-z0-9]+)*$``.

    >>> _is_valid_name('my-skill')
    True
    >>> _is_valid_name('MySkill')
    False
    >>> _is_valid_name('')
    False
    """
    import re

    return bool(re.match(r"^[a-z0-9]+(-[a-z0-9]+)*$", name))
