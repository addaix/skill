"""One skill that cannot be read is skipped with a message; the others are linked, installed, listed and found."""

import importlib
import os
import re

import pytest

from skill.backends import LocalDirSource
from skill.base import Skill, SkillMeta
from skill.create import validate
from skill.install import install_from_package, link_skills
from skill.search import _search_local
from skill.stores import LocalSkillStore

GOOD = "---\nname: {name}\ndescription: Greets people.\n---\nSay hello.\n"
UNREADABLE = {  # nothing of it can be shown
    "unquoted-colon": (b"---\nname: bad\ndescription: Use when: asked\n---\nBody.\n", "not valid YAML.*line 2"),
    "a-tab": (b"---\nname: bad\n\tdescription: x\n---\nBody.\n", "not valid YAML.*line 2"),
    "not-a-mapping": (b"---\n- name\n- description\n---\nBody.\n", "mapping"),
    "no-such-date": (b"---\nname: bad\ndescription: x\nupdated: 2026-13-45\n---\nBody.\n", "not valid YAML"),
    "wrong-tag": (b"---\nname: bad\ndescription: x\non: !!bool maybe\n---\nBody.\n", "not valid YAML"),
    "not-utf-8": (b"---\nname: bad\ndescription: caf\x81\n---\nBody.\n", "cannot be read"),
}
UNUSABLE = {  # it is listed, and neither linked nor installed
    "number": (b"---\nname: bad\ndescription: 5\n---\nBody.\n", "must be text"),
    "metadata-text": (b"---\nname: bad\ndescription: x\nmetadata: y\n---\nBody.\n", "must be a mapping"),
    "metadata-false": (b"---\nname: bad\ndescription: x\nmetadata: false\n---\nBody.\n", "must be a mapping"),
    "long-dependency": (b"---\nname: bad\ndescription: x\nmetadata: {dependencies: ['a/b/c/d']}\n---\nBody.\n", "not skill keys: a/b/c/d"),
    "number-dependency": (b"---\nname: bad\ndescription: x\nmetadata: {dependencies: [5]}\n---\nBody.\n", "not skill keys: 5"),
}


@pytest.fixture(params=[*UNREADABLE, *UNUSABLE])
def skills(request, tmp_path):
    """``(folder, message)``: three skills under one owner, the first of which cannot be read."""
    content, message = (UNREADABLE | UNUSABLE)[request.param]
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


@pytest.mark.parametrize("skills", UNREADABLE, indirect=True)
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


@pytest.mark.parametrize("skills", UNUSABLE, indirect=True)
def test_what_can_be_shown_is_still_listed_and_found(skills, recwarn):
    folder, _ = skills
    store = LocalSkillStore(root=folder.parent)
    assert [info.name for info in store.list_info()] == ["bad", "greet", "wave"]
    assert [info.name for info in LocalDirSource(folder.parent).search("bad")] == ["bad"]
    assert not recwarn.list


def test_a_folder_that_may_not_be_opened_is_skipped(tmp_path):
    folder = tmp_path / "skills"
    for name in ("closed", "greet"):
        (folder / name).mkdir(parents=True)
        (folder / name / "SKILL.md").write_text(GOOD.format(name=name), encoding="utf-8")
    (folder / "closed").chmod(0)
    target = tmp_path / "target"
    target.mkdir()
    try:
        if os.access(folder / "closed", os.X_OK):
            pytest.skip("this user, or this system, opens every folder")
        with pytest.warns(UserWarning, match="Skipping invalid skill 'closed'.*cannot be read"):
            assert list(link_skills(str(folder), target=str(target), copy=True)) == ["greet"]
    finally:
        (folder / "closed").chmod(0o755)


def test_a_skill_is_written_and_read_as_utf_8_whatever_the_locale(tmp_path, monkeypatch):
    monkeypatch.setattr("locale.getpreferredencoding", lambda *a: "ascii")
    skill = Skill(meta=SkillMeta(name="greet", description="Greets people."), body="Say \u201chello\u201d.")
    skill.write_to(tmp_path / "greet")
    assert "\u201chello\u201d".encode() in (tmp_path / "greet" / "SKILL.md").read_bytes()
    assert Skill.from_path(tmp_path / "greet").body == skill.body


def test_validate_says_what_is_wrong(skills):
    folder, message = skills
    assert any(re.search(message, issue) for issue in validate(str(folder / "bad")))


def test_an_empty_metadata_key_is_no_metadata(tmp_path, recwarn):
    folder = tmp_path / "skills"
    (folder / "greet").mkdir(parents=True)
    text = "---\nname: greet\ndescription: Greets people.\nmetadata:\nallowed-tools:\n---\nSay hello.\n"
    (folder / "greet" / "SKILL.md").write_text(text, encoding="utf-8")
    target = tmp_path / "target"
    target.mkdir()
    assert list(link_skills(str(folder), target=str(target), copy=True)) == ["greet"]
    assert not recwarn.list
