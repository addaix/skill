"""Core data model and SKILL.md parsing."""

import warnings
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import re

import yaml


# ---------------------------------------------------------------------------
# Parsing helpers (pure functions)
# ---------------------------------------------------------------------------


#: A plain part of a path: nothing that a command line or a file system reads otherwise.
_PART = r"(?!\.\.?(?:/|$))[A-Za-z0-9_.][A-Za-z0-9_.-]*"
#: A skill's folder, or its SKILL.md, in the default branch of a repository.
_ON_GITHUB = re.compile(
    rf"https?://(?:www\.)?github\.com/(?P<repo>{_PART}/{_PART})"
    rf"/(?:tree/(?:HEAD|main|master)/(?P<folder>{_PART}(?:/{_PART})*)/?"
    rf"|blob/(?:HEAD|main|master)/(?P<parent>{_PART}(?:/{_PART})*)/SKILL\.md)"
)
_FRONTMATTER = re.compile(r"\A---[ \t]*\r?\n(.*?)^---[ \t]*(?:\r?\n|\Z)", re.S | re.M)


def split_frontmatter(content: str) -> tuple[str, str] | None:
    """``(yaml_text, body)`` of markdown that opens with a ``---`` frontmatter block,
    else ``None``. The closing ``---`` must be a line of its own, so a value holding
    ``---`` does not end the block (addaix/skill#35).

    >>> split_frontmatter("---\\ndescription: a --- b\\nname: x\\n---\\nbody")
    ('description: a --- b\\nname: x\\n', 'body')
    >>> split_frontmatter("no frontmatter") is None
    True
    """
    match = _FRONTMATTER.match(content)
    if match is None:
        return None
    return match.group(1), content[match.end() :]


def parse_frontmatter(content: str) -> tuple[dict, str]:
    """Parse YAML frontmatter delimited by ``---`` from markdown content.

    >>> meta, body = parse_frontmatter("---\\nname: test\\ndescription: A test\\n---\\n# Hello")
    >>> meta['name']
    'test'
    >>> body.strip()
    '# Hello'
    >>> parse_frontmatter("no frontmatter here")
    ({}, 'no frontmatter here')

    Raises ``yaml.YAMLError``, and nothing else, for frontmatter that is not a YAML mapping.
    """
    content = content.lstrip()
    parts = split_frontmatter(content)
    if parts is None:
        return {}, content
    yaml_str, body = parts
    try:
        meta = yaml.safe_load(yaml_str) or {}
    except yaml.YAMLError:
        raise
    except Exception as error:  # whatever a wrong tag, or no such date, raises
        raise yaml.YAMLError(f"{type(error).__name__}: {error}") from error
    if not isinstance(meta, dict):
        raise yaml.YAMLError(
            f"frontmatter must be a mapping of keys to values, not {type(meta).__name__}"
        )
    return meta, body


def render_frontmatter(meta: dict) -> str:
    """Render a dict as YAML frontmatter block.

    >>> print(render_frontmatter({'name': 'test', 'description': 'A test'}))
    ---
    name: test
    description: A test
    ---
    <BLANKLINE>
    """
    yaml_str = yaml.dump(meta, default_flow_style=False, sort_keys=False).rstrip()
    return f"---\n{yaml_str}\n---\n"


# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------


#: Top-level frontmatter keys ``SkillMeta`` models as named fields. Anything else
#: is an unknown/namespaced key (e.g. another tool's ``coact:`` block) and is kept
#: verbatim in :attr:`SkillMeta.extra` so it survives a parse→render round-trip.
KNOWN_FRONTMATTER_KEYS = frozenset(
    {
        "name",
        "description",
        "audience",
        "license",
        "compatibility",
        "metadata",
        "allowed-tools",
    }
)


@dataclass
class SkillMeta:
    """Parsed YAML frontmatter from a SKILL.md file.

    >>> m = SkillMeta(name='test', description='A test skill')
    >>> m.name
    'test'

    Unknown/namespaced top-level keys are preserved in :attr:`extra` and re-emitted
    on render, so a tool's additive frontmatter block isn't silently dropped:

    >>> m = SkillMeta(name='t', description='d', extra={'coact': {'model': 'sonnet'}})
    >>> m.to_dict()['coact']
    {'model': 'sonnet'}
    """

    name: str
    description: str
    audience: str | None = None
    license: str | None = None
    compatibility: str | None = None
    metadata: dict[str, str] = field(default_factory=dict)
    allowed_tools: list[str] = field(default_factory=list)
    #: Unknown/namespaced top-level frontmatter keys, kept verbatim for round-trip.
    extra: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict:
        """Convert to a dict suitable for YAML frontmatter, omitting None values.

        Named fields render first (stable order); preserved :attr:`extra` keys
        follow, so namespaced blocks survive ``parse_skill_md`` → ``render_skill_md``.
        """
        d = {"name": self.name, "description": self.description}
        if self.audience is not None:
            d["audience"] = self.audience
        if self.license is not None:
            d["license"] = self.license
        if self.compatibility is not None:
            d["compatibility"] = self.compatibility
        if self.metadata:
            d["metadata"] = self.metadata
        if self.allowed_tools:
            d["allowed-tools"] = self.allowed_tools
        for key, value in self.extra.items():
            # never let a stray extra key shadow a named field
            if key not in d and key not in {"allowed_tools"}:
                d[key] = value
        return d


def _meta_from_dict(d: dict) -> SkillMeta:
    """Construct a SkillMeta from a frontmatter dict.

    >>> m = _meta_from_dict({'name': 'x', 'description': 'y', 'license': 'MIT'})
    >>> m.license
    'MIT'

    >>> _meta_from_dict({'name': 'x', 'description': 'y', 'coact': {'a': 1}}).extra
    {'coact': {'a': 1}}

    A key left empty (``metadata:`` with nothing after it) reads as its default:

    >>> _meta_from_dict({'name': 'x', 'description': None, 'metadata': None}).metadata
    {}
    """

    def given(key: str, default):
        return default if d.get(key) is None else d[key]

    return SkillMeta(
        name=given("name", ""),
        description=given("description", ""),
        audience=d.get("audience"),
        license=d.get("license"),
        compatibility=d.get("compatibility"),
        metadata=given("metadata", {}),
        allowed_tools=given("allowed-tools", []),
        extra={k: v for k, v in d.items() if k not in KNOWN_FRONTMATTER_KEYS},
    )


def parse_skill_md(content: str) -> tuple[SkillMeta, str]:
    """Parse a SKILL.md string into (SkillMeta, body).

    >>> meta, body = parse_skill_md("---\\nname: foo\\ndescription: bar\\n---\\nHello")
    >>> meta.name
    'foo'
    >>> body
    'Hello'
    """
    raw_meta, body = parse_frontmatter(content)
    return _meta_from_dict(raw_meta), body


def render_skill_md(meta: SkillMeta, body: str) -> str:
    """Render a SKILL.md string from meta and body.

    >>> s = render_skill_md(SkillMeta(name='x', description='y'), 'Hello')
    >>> 'name: x' in s and 'Hello' in s
    True
    """
    return render_frontmatter(meta.to_dict()) + body


# ---------------------------------------------------------------------------
# Resource discovery
# ---------------------------------------------------------------------------

_RESOURCE_DIRS = ("scripts", "references", "assets")


def discover_resources(path: Path) -> dict[str, list[str]]:
    """Scan a skill directory for bundled resource subdirectories.

    >>> import tempfile
    >>> with tempfile.TemporaryDirectory() as d:
    ...     p = Path(d)
    ...     (p / 'scripts').mkdir()
    ...     (p / 'scripts' / 'run.py').touch()
    ...     r = discover_resources(p)
    ...     r['scripts']
    ['run.py']
    """
    resources = {}
    for dirname in _RESOURCE_DIRS:
        subdir = path / dirname
        if subdir.is_dir():
            resources[dirname] = sorted(f.name for f in subdir.iterdir() if f.is_file())
    return resources


# ---------------------------------------------------------------------------
# Skill and SkillInfo
# ---------------------------------------------------------------------------


@dataclass
class Skill:
    """A fully parsed skill: frontmatter + body + resource manifest.

    >>> s = Skill(meta=SkillMeta(name='test', description='A test'), body='# Hello')
    >>> s.meta.name
    'test'
    """

    meta: SkillMeta
    body: str
    resources: dict[str, list[str]] = field(default_factory=dict)
    source_path: Path | None = None

    @classmethod
    def from_path(cls, path: Path) -> "Skill":
        """Load a Skill from a directory containing SKILL.md.

        ``path`` should be the skill directory (containing SKILL.md).
        """
        skill_md = path / "SKILL.md"
        if not skill_md.exists():
            raise FileNotFoundError(f"No SKILL.md found in {path}")
        meta, body = parse_skill_md(skill_md.read_text(encoding="utf-8"))
        resources = discover_resources(path)
        return cls(meta=meta, body=body, resources=resources, source_path=path)

    @classmethod
    def from_string(cls, content: str) -> "Skill":
        """Parse a Skill from a SKILL.md string (no resource discovery).

        >>> s = Skill.from_string("---\\nname: x\\ndescription: y\\n---\\nbody")
        >>> s.meta.name
        'x'
        """
        meta, body = parse_skill_md(content)
        return cls(meta=meta, body=body)

    def to_string(self) -> str:
        """Render this skill as a SKILL.md string."""
        return render_skill_md(self.meta, self.body)

    def write_to(self, path: Path) -> None:
        """Write this skill to a directory, creating SKILL.md and resource dirs."""
        path.mkdir(parents=True, exist_ok=True)
        (path / "SKILL.md").write_text(self.to_string(), encoding="utf-8")
        for dirname, files in self.resources.items():
            (path / dirname).mkdir(exist_ok=True)


def _has_skill_md(folder: Path) -> bool:
    """Whether ``folder`` holds a SKILL.md, or may: one that may not be looked at counts, so that :func:`_load_skill` says so."""
    try:
        (folder / "SKILL.md").stat()
    except (FileNotFoundError, NotADirectoryError, ValueError):  # ValueError: no path
        return False
    except OSError:
        return True
    return True


def _skill_keys(root: Path) -> Iterator[str]:
    """``owner/name`` of each skill folder under ``root``, in order; an owner's folder that may not be listed is skipped with a warning."""
    if not root.exists():
        return
    for owner_dir in sorted(root.iterdir()):
        if not owner_dir.is_dir():
            continue
        try:
            skill_dirs = sorted(owner_dir.iterdir())
        except OSError as error:
            warnings.warn(
                f"Skipping unreadable folder {owner_dir}: {error}", stacklevel=2
            )
            continue
        for skill_dir in skill_dirs:
            if _has_skill_md(skill_dir):
                yield f"{owner_dir.name}/{skill_dir.name}"


#: YAML's words for what it sees only later: an open quote or bracket, a forgotten colon.
_SEEN_LATE = re.compile(r"end of stream|<stream end>|could not find expected ':'")


def _where(error: yaml.YAMLError, path: Path) -> str:
    """`` (line N)``, the line of SKILL.md an error is about, or nothing when it names none.
    A mistake inside brackets may be the bracket that is not closed: both lines are named."""
    problem = str(getattr(error, "problem", ""))
    mark, opened = (getattr(error, f"{m}_mark", None) for m in ("problem", "context"))
    if _SEEN_LATE.search(problem):
        mark, opened = opened or mark, None
    if mark is None:
        return ""
    text = (path / "SKILL.md").read_text(encoding="utf-8")
    before = text[: len(text) - len(text.lstrip())].count("\n") + 2  # up to the ``---``
    where = f"line {before + mark.line}"
    if opened and opened.line != mark.line and problem.startswith("expected ',' or"):
        where += f", in what opens on line {before + opened.line}"
    return f" ({where})"


def _load_skill(path: Path, *, only_to_show: bool = False) -> tuple[Skill | None, str]:
    """``(skill, "")`` for a skill directory, or ``(None, why)`` when its SKILL.md cannot be used.

    For whoever goes through many skills: one that does not parse is reported, not raised.
    ``only_to_show`` lets a name, a description or a metadata of the wrong type pass.

    >>> import tempfile
    >>> d = Path(tempfile.mkdtemp())
    >>> _ = (d / 'SKILL.md').write_text("---\\nname: x\\ndescription: Use when: asked\\n---\\nbody")
    >>> _load_skill(d)
    (None, 'Frontmatter is not valid YAML: mapping values are not allowed here (line 3)')
    """
    try:
        skill = Skill.from_path(path)
    except yaml.YAMLError as error:
        what = getattr(error, "problem", None) or str(error).partition("\n")[0]
        return None, f"Frontmatter is not valid YAML: {what}{_where(error, path)}"
    except (OSError, ValueError) as error:  # ValueError: not UTF-8
        return None, f"SKILL.md cannot be read: {error}"
    if only_to_show:
        return skill, ""
    for key, kind in (("name", str), ("description", str), ("metadata", dict)):
        if not isinstance(value := getattr(skill.meta, key), kind):
            wanted = "text" if kind is str else "a mapping"
            return None, f"{key!r} must be {wanted}, not {type(value).__name__}"
    return skill, ""


@dataclass
class SkillInfo:
    """Lightweight metadata for search results (no body).

    >>> si = SkillInfo(canonical_key='owner/test', name='test', description='A test', source='local')
    >>> si.canonical_key
    'owner/test'
    """

    canonical_key: str
    name: str
    description: str
    source: str
    url: str | None = None
    owner: str | None = None
    installed: bool = False

    @property
    def on_github(self) -> tuple[str, str] | None:
        """``(owner/repo, path of the SKILL.md)`` of a skill whose ``url`` leads to its
        folder or file on GitHub: the arguments of :func:`skill.install_from_github`. None
        for any other url: elsewhere, a repository without saying which skill of it, a
        skill that is the whole repository (which ``gh skill`` does not install), a branch
        other than ``main``, ``master`` or ``HEAD``, or a name with unusual characters.

        >>> url = 'https://github.com/anthropics/skills/tree/main/skills/pdf'
        >>> SkillInfo('anthropics/skills/pdf', 'PDF', '', 'awesome-list', url=url).on_github
        ('anthropics/skills', 'skills/pdf/SKILL.md')
        >>> SkillInfo('a/x', 'x', '', 'composio', url='https://composio.dev/x').on_github
        """
        found = _ON_GITHUB.fullmatch(self.url or "")
        if found is None:
            return None
        folder = found["folder"] or found["parent"]
        if folder.rsplit("/", 1)[-1] in ("skills", "SKILL.md"):  # a collection; a file
            return None
        return found["repo"], f"{folder}/SKILL.md"

    def __str__(self) -> str:
        marker = "✓" if self.installed else " "
        return f"{marker} {self.canonical_key}  {self.description}  ({self.source})"
