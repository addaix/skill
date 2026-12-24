"""Search facade: local keyword search + remote backend dispatch."""

from itertools import chain, zip_longest

from skill.base import SkillInfo
from skill.stores import LocalSkillStore
from skill.config import load_config
from skill.registry import Registry
from skill.backends import SkillSource


backends: Registry[SkillSource] = Registry("backends")
"""Registry of remote skill backends (e.g., github, local directories)."""


_defaults_registered = False


def _ensure_default_backends() -> None:
    """Register the built-in backends on first use, once: one deleted since stays so.

    A plugin of the same name goes first.
    """
    global _defaults_registered
    if _defaults_registered:
        return
    backends._load_entry_points()
    if "github" not in backends._items:
        try:
            from skill.backends.github import GitHubSkillSource

            backends.register("github", GitHubSkillSource())
        except Exception:
            pass
    if "smithery" not in backends._items:
        try:
            from skill.backends.smithery import SmitherySkillSource

            backends.register("smithery", SmitherySkillSource())
        except Exception:
            pass
    if "composio" not in backends._items:
        try:
            from skill.backends.composio import ComposioSkillSource

            backends.register("composio", ComposioSkillSource())
        except Exception:
            pass  # Requires COMPOSIO_API_KEY
    if "awesome-list" not in backends._items:
        try:
            from skill.backends.awesome_list import AwesomeListSource

            backends.register("awesome-list", AwesomeListSource())
        except Exception:
            pass
    if "skillsdirectory" not in backends._items:
        try:
            from skill.backends.skillsdirectory import SkillsDirectorySource

            backends.register("skillsdirectory", SkillsDirectorySource())
        except Exception:
            pass  # Requires SKILLSDIRECTORY_API_KEY
    _defaults_registered = True  # last: another thread may be here at the same time


def _search_local(
    query: str,
    *,
    max_results: int = 10,
    store: LocalSkillStore | None = None,
) -> list[SkillInfo]:
    """Keyword search over locally installed skills.

    >>> import tempfile; from pathlib import Path
    >>> _search_local('nonexistent', store=LocalSkillStore(root=Path(tempfile.mkdtemp())))
    []
    """
    if store is None:
        store = LocalSkillStore()
    query_lower = query.lower()
    results = []
    for info in store.list_info():
        text = f"{info.name} {info.description}".lower()
        if query_lower in text:
            results.append(info)
            if len(results) >= max_results:
                break
    return results


def _search_remote(
    query: str,
    *,
    backend_names: list[str] | None = None,
    max_results: int = 10,
) -> list[SkillInfo]:
    """Dispatch search to configured remote backends, each for ``max_results``.

    The answers are taken in turn, the first of each backend, then the second of each,
    so that whoever cuts the list keeps something of each, as far as the limit goes.
    """
    _ensure_default_backends()
    config = load_config()
    answers = []

    # Map backend names to their config enable flags
    _enable_flags = {
        "github": "github_enabled",
        "smithery": "smithery_enabled",
        "composio": "composio_enabled",
        "awesome-list": "awesome_list_enabled",
        "skillsdirectory": "skillsdirectory_enabled",
    }

    for name, source in backends.items():
        if backend_names is not None and name not in backend_names:
            continue
        flag = _enable_flags.get(name)
        if flag and not getattr(config, flag, True):
            continue
        try:
            answers.append(list(source.search(query, max_results=max_results)))
        except Exception:
            pass  # Graceful degradation on network errors

    turns = chain.from_iterable(zip_longest(*answers))
    return [info for info in turns if info is not None]


def search(
    query: str,
    *,
    max_results: int = 10,
    local_only: bool = False,
    backends: list[str] | None = None,
) -> list[SkillInfo]:
    """Search for skills across local index and remote backends.

    With ``local_only=True``, only searches locally installed skills.
    Otherwise, searches both local and remote, with local results first; those of the
    remote backends are taken in turn.

    >>> isinstance(search('test', local_only=True, max_results=0), list)
    True
    """
    results = _search_local(query, max_results=max_results)

    if not local_only and len(results) < max_results:
        remote = _search_remote(query, backend_names=backends, max_results=max_results)
        # Deduplicate by canonical_key
        seen = {r.canonical_key for r in results}
        for r in remote:
            if r.canonical_key not in seen:
                results.append(r)
                seen.add(r.canonical_key)
    return results[:max_results]
