"""search over the remote backends: which are asked, and how they share the results."""

import sys

import pytest

from skill.base import SkillInfo
from skill.config import SkillConfig
from skill.registry import Registry
from skill.search import search

search_module = sys.modules["skill.search"]  # ``skill.search`` is the function
BUILT_IN = {"github", "smithery", "awesome-list"}  # the two others need a key


class FakeSource:
    homepage = None

    def __init__(self, name, n=20, keys=None):
        self.name = name
        self.keys = keys or [f"{name}/skill-{i}" for i in range(n)]

    def search(self, query, *, max_results=10):
        return [
            SkillInfo(canonical_key=k, name=k.split("/")[1], description="", source=self.name)
            for k in self.keys[:max_results]
        ]


@pytest.fixture
def backends(monkeypatch):
    """An empty registry, as at the start of a program, and no local skill."""
    registry = Registry("backends")
    monkeypatch.setattr(search_module, "backends", registry)
    monkeypatch.setattr(search_module, "_defaults_registered", False, raising=False)
    monkeypatch.setattr(search_module, "_search_local", lambda *a, **k: [])
    monkeypatch.setattr(search_module, "load_config", SkillConfig)
    return registry


@pytest.mark.parametrize("look", [repr, len, list, lambda r: "github" in r])
def test_looking_at_the_registry_first_does_not_lose_the_built_in_ones(backends, look):
    look(backends)
    search_module._ensure_default_backends()
    assert BUILT_IN <= set(backends)


def test_a_deleted_or_replaced_backend_stays_so(backends):
    mine = backends.register("github", FakeSource("github"))
    search_module._ensure_default_backends()
    assert backends["github"] is mine
    del backends["smithery"]
    search_module._ensure_default_backends()
    assert "smithery" not in backends


@pytest.fixture
def two(backends, monkeypatch):
    monkeypatch.setattr(search_module, "_ensure_default_backends", lambda: None)
    backends.register("first", FakeSource("first"))
    backends.register("second", FakeSource("second", n=2))
    return backends


def test_the_first_backend_does_not_hide_the_others(two):
    assert [r.canonical_key for r in search("x", max_results=6)] == [
        "first/skill-0",
        "second/skill-0",
        "first/skill-1",
        "second/skill-1",
        "first/skill-2",
        "first/skill-3",
    ]


def test_a_skill_found_twice_takes_one_place(two):
    two.register("third", FakeSource("third", keys=["first/skill-0", "second/skill-0"]))
    keys = [r.canonical_key for r in search("x", max_results=6)]
    assert len(keys) == len(set(keys)) == 6


def test_a_failing_backend_leaves_the_others(two):
    class Broken(FakeSource):
        def search(self, query, *, max_results=10):
            raise OSError("offline")

    two.register("broken", Broken("broken"))
    assert len(search("x", max_results=4)) == 4


def test_only_the_named_backends_are_asked(two):
    assert {r.source for r in search("x", backends=["second"])} == {"second"}
