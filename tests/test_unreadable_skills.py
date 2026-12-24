"""One skill that cannot be read is skipped with a message; the others are linked, installed, listed and found."""

import importlib

import pytest

from skill.backends import LocalDirSource
from skill.create import validate
from skill.install import install_from_package, link_skills
from skill.search import _search_local
from skill.stores import LocalSkillStore

GOOD = "---\nname: {name}\ndescription: Greets people.\n---\nSay hello.\n"
UNREADABLE = {
    "unquoted-colon": (b"---\nname: bad\ndescription: Use when: asked\n---\nBody.\n", "not valid YAML"),
    "not-a-mapping": (b"---\n- name\n- description\n---\nBody.\n", "mapping"),
    "no-such-date": (b"---\nname: bad\ndescription: x\nupdated: 2026-13-45\n---\nBody.\n", "cannot be read"),
    "not-utf-8": (b"---\nname: bad\ndescription: caf\x81\n---\nBody.\n", "cannot be read"),
    "number": (b"---\nname: bad\ndescription: 5\n---\nBody.\n", "must be text"),
    "metadata-text": (b"---\nname: bad\ndescription: x\nmetadata: y\n---\nBody.\n", "must be a mapping"),
}


@pytest.fixture(params=UNREADABLE)
def skills(request, tmp_path):
    """``(folder, message)``: three skills under one owner, the first of which cannot be read."""
    content, message = UNREADABLE[request.param]
    folder = tmp_path / "skills" / "alice"
    for name in ("bad", "greet", "wave"):
        (folder / name).mkdir(parents=True)
        (folder / name / "SKILL.md").write_text(GOOD.format(name=name), encoding="utf-8")
    (folder / "bad" / "SKILL.md").write_bytes(content)
    return folder, message


def test_link_skills_links_the_others(skills, tmp_path):
    folder, message = skills
    target = tmp_path / "target"
    target.mkdir()
    with pytest.warns(UserWarning, match=f"Skipping invalid skill 'bad'.*{message}"):
        linked = link_skills(str(folder), target=str(target), copy=True)
    assert sorted(linked) == ["greet", "wave"]
    assert sorted(p.name for p in target.iterdir()) == ["greet", "wave"]


def test_install_from_package_installs_the_others(skills, tmp_path, monkeypatch):
    folder, message = skills
    install_module = importlib.import_module("skill.install")  # the package exports a function of this name
    monkeypatch.setattr(install_module, "find_package_skills", lambda distribution: folder)
    project = tmp_path / "project"
    project.mkdir()
    with pytest.warns(UserWarning, match=f"Skipping invalid skill 'bad'.*{message}"):
        installed = install_from_package("demo", agent_targets=["claude-code"], project_dir=project, copy=True)
    assert sorted(installed) == ["greet", "wave"]


def test_the_others_are_listed_and_found(skills):
    folder, message = skills
    store = LocalSkillStore(root=folder.parent)
    skipped = f"Skipping unreadable skill 'alice/bad'.*{message}"
    with pytest.warns(UserWarning, match=skipped):
        assert [info.name for info in store.list_info()] == ["greet", "wave"]
    with pytest.warns(UserWarning, match=skipped):
        assert [info.name for info in _search_local("greets", store=store)] == ["greet", "wave"]
    with pytest.warns(UserWarning, match=skipped):
        assert [info.name for info in LocalDirSource(folder.parent).search("greets")] == ["greet", "wave"]


def test_validate_says_what_is_wrong(skills):
    folder, message = skills
    assert any(message in issue for issue in validate(str(folder / "bad")))


def test_an_empty_metadata_key_is_no_metadata(tmp_path, recwarn):
    folder = tmp_path / "skills"
    (folder / "greet").mkdir(parents=True)
    text = "---\nname: greet\ndescription: Greets people.\nmetadata:\nallowed-tools:\n---\nSay hello.\n"
    (folder / "greet" / "SKILL.md").write_text(text, encoding="utf-8")
    target = tmp_path / "target"
    target.mkdir()
    assert list(link_skills(str(folder), target=str(target), copy=True)) == ["greet"]
    assert not recwarn.list
