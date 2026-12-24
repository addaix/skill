"""Storage layer: LocalSkillStore and SourcedSkillStore via dol."""

import json
import warnings
from collections.abc import MutableMapping, Iterator
from pathlib import Path

from skill.base import Skill, SkillInfo, _has_skill_md, _load_skill
from skill.config import skills_dir
from skill.util import ParsedKey

_SOURCE_META_FILE = "_source.json"


class LocalSkillStore(MutableMapping):
    """Filesystem-backed MutableMapping[str, Skill] over the canonical skills directory.

    Keys are canonical ``owner/name`` strings. Each skill is stored as a
    directory containing ``SKILL.md`` and optional resource subdirectories.

    >>> import tempfile
    >>> store = LocalSkillStore(root=Path(tempfile.mkdtemp()))
    >>> len(store)
    0
    >>> list(store)
    []
    """

    def __init__(self, root: Path | None = None) -> None:
        self.root = Path(root) if root is not None else skills_dir()
        self.root.mkdir(parents=True, exist_ok=True)

    def _key_to_path(self, key: str) -> Path:
        pk = ParsedKey.from_string(key)
        return self.root / pk.owner / pk.name

    def __getitem__(self, key: str) -> Skill:
        path = self._key_to_path(key)
        if not (path / "SKILL.md").exists():
            raise KeyError(key)
        return Skill.from_path(path)

    def __setitem__(self, key: str, skill: Skill) -> None:
        path = self._key_to_path(key)
        skill.write_to(path)

    def set_source_meta(
        self, key: str, *, url: str | None = None, source: str | None = None
    ) -> None:
        """Store source metadata (URL, origin) alongside a skill."""
        path = self._key_to_path(key) / _SOURCE_META_FILE
        meta = {}
        if path.exists():
            meta = json.loads(path.read_text())
        if url is not None:
            meta["url"] = url
        if source is not None:
            meta["source"] = source
        if meta:
            path.write_text(json.dumps(meta, indent=2) + "\n")

    def get_source_meta(self, key: str) -> dict:
        """Read source metadata for a skill, or empty dict if none."""
        path = self._key_to_path(key) / _SOURCE_META_FILE
        if path.exists():
            return json.loads(path.read_text())
        return {}

    def __delitem__(self, key: str) -> None:
        import shutil

        path = self._key_to_path(key)
        if not path.exists():
            raise KeyError(key)
        shutil.rmtree(path)
        # Clean up empty owner directory
        owner_dir = path.parent
        if owner_dir.exists() and not any(owner_dir.iterdir()):
            owner_dir.rmdir()

    def __iter__(self) -> Iterator[str]:
        if not self.root.exists():
            return
        for owner_dir in sorted(self.root.iterdir()):
            if not owner_dir.is_dir():
                continue
            for skill_dir in sorted(owner_dir.iterdir()):
                if _has_skill_md(skill_dir):
                    yield f"{owner_dir.name}/{skill_dir.name}"

    def __len__(self) -> int:
        return sum(1 for _ in self)

    def __contains__(self, key: object) -> bool:
        if not isinstance(key, str):
            return False
        return (self._key_to_path(key) / "SKILL.md").exists()

    def list_info(self) -> list[SkillInfo]:
        """Return SkillInfo for all locally stored skills, skipping any that cannot be read, with a warning."""
        result = []
        for key in self:
            path = self._key_to_path(key)
            skill, unreadable = _load_skill(path, only_to_show=True)
            if skill is None:
                warnings.warn(
                    f"Skipping unreadable skill {key!r} at {path}: {unreadable}",
                    stacklevel=2,
                )
                continue
            pk = ParsedKey.from_string(key)
            source_meta = self.get_source_meta(key)
            result.append(
                SkillInfo(
                    canonical_key=key,
                    name=str(skill.meta.name),
                    description=str(skill.meta.description),
                    source=source_meta.get("source", "local"),
                    url=source_meta.get("url"),
                    owner=pk.owner,
                    installed=True,
                )
            )
        return result

    def __repr__(self) -> str:
        return f"{type(self).__name__}(root={self.root!r})"
