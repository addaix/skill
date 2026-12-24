"""One skill that cannot be read is skipped with a message; the others are linked, installed, listed and found."""

import importlib
import os
import re
import subprocess
import sys

import pytest

from skill.backends import LocalDirSource
from skill.base import Skill, SkillMeta
from skill.create import check_dependencies, validate
from skill.install import install_from_package, link_skills
from skill.search import _search_local
from skill.stores import LocalSkillStore

GOOD = "---\nname: {name}\ndescription: Greets people.\n---\nSay hello.\n"
UNREADABLE = {  # nothing of it can be shown
    "unquoted-colon": (b"---\nname: bad\ndescription: Use when: asked\n---\nBody.\n", "not valid YAML.*line 3"),
    "a-tab": (b"---\nname: bad\n\tdescription: x\n---\nBody.\n", "not valid YAML.*line 3"),
    "open-quote": (b"\n\n---\nname: bad\ndescription: 'x\nmore: y\n---\nBody.\n", "not valid YAML.*line 5"),
    "open-bracket": (b"---\nname: bad\ndescription: x\ntags: [a, b\n---\nBody.\n", "not valid YAML.*line 4"),
    "open-bracket-before-a-key": (b"---\nname: bad\ntags: [a, b\nmore: y\n---\nBody.\n", "not valid YAML.*line 4, in what opens on line 3"),
    "in-a-list": (b"---\nname: bad\ntags: [\n  a,\n  b\n  c: d e: f,\n]\n---\nBody.\n", "not valid YAML.*line 6"),
    "no-colon": (b"---\nname: bad\ndescription x\nmore: y\n---\nBody.\n", "not valid YAML.*line 3"),
    "no-colon-at-the-end": (b"---\nname: bad\ndescription x\n---\nBody.\n", "not valid YAML.*line 3"),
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


@pytest.fixture
def closed(tmp_path):
    """``(folder, close)``: two skills under one owner, and a way to close a folder until the test ends."""
    folder, shut = tmp_path / "skills" / "alice", []
    for name in ("closed", "greet"):
        (folder / name).mkdir(parents=True)
        (folder / name / "SKILL.md").write_text(GOOD.format(name=name), encoding="utf-8")

    def close(path):
        shut.append(path)
        path.chmod(0)
        if os.access(path, os.X_OK):
            pytest.skip("this user, or this system, opens every folder")

    yield folder, close
    for path in shut:
        path.chmod(0o755)


@pytest.mark.parametrize("backwards", [False, True])
def test_a_folder_that_may_not_be_opened_is_skipped(closed, tmp_path, monkeypatch, backwards):
    folder, close = closed
    close(folder / "closed")
    listed = type(folder).iterdir
    monkeypatch.setattr(type(folder), "iterdir", lambda self: iter(sorted(listed(self), reverse=backwards)))
    target = tmp_path / "target"
    target.mkdir()
    with pytest.warns(UserWarning, match="Skipping invalid skill 'closed'.*cannot be read"):
        assert list(link_skills(str(folder), target=str(target), copy=True)) == ["greet"]
    assert any("cannot be read" in issue for issue in validate(str(folder / "closed")))
    store = LocalSkillStore(root=folder.parent)
    needy = Skill(meta=SkillMeta(name="x", description="y", metadata={"dependencies": ["alice/closed", "a" * 300 + "/b"]}), body="")
    assert ["Missing dependencies: alice/closed, " + "a" * 300 + "/b"] == check_dependencies(needy, store=store)


def test_a_closed_folder_that_is_no_skill_does_not_hide_the_skills_beside_it(closed, tmp_path):
    folder, close = closed
    root = tmp_path / "project"
    (root / "private").mkdir(parents=True)
    folder.rename(root / "skills")
    close(root / "private")
    target = tmp_path / "target"
    target.mkdir()
    assert sorted(link_skills(str(root), target=str(target), copy=True)) == ["closed", "greet"]


def test_a_target_that_holds_a_closed_folder_is_not_taken_for_one_of_skills(closed, tmp_path):
    folder, close = closed
    documents = tmp_path / "documents"
    (documents / "private").mkdir(parents=True)
    (documents / "letters.txt").write_text("Dear Ada", encoding="utf-8")
    close(documents / "private")
    with pytest.raises(ValueError):
        link_skills(str(folder), target=str(documents), copy=True)


def test_a_project_s_skills_that_can_be_read_come_before_closed_ones(closed, tmp_path):
    folder, close = closed
    root = tmp_path / "project"
    (root / "skills" / "cache").mkdir(parents=True)
    (root / ".claude").mkdir()
    folder.rename(root / ".claude" / "skills")
    close(root / "skills" / "cache")
    target = tmp_path / "target"
    target.mkdir()
    assert sorted(link_skills(str(root), target=str(target), copy=True)) == ["closed", "greet"]


def test_a_package_s_skills_that_can_be_read_come_before_closed_ones(closed, tmp_path, monkeypatch):
    folder, close = closed
    install_module = importlib.import_module("skill.install")
    package = tmp_path / "lib" / "demoxyz"
    (package / "data" / "skills" / "shut").mkdir(parents=True)
    (package / "__init__.py").write_text("")
    folder.rename(package / "_skills")
    close(package / "data" / "skills" / "shut")
    info = tmp_path / "lib" / "demoxyz-1.dist-info"
    info.mkdir()
    (info / "METADATA").write_text("Metadata-Version: 2.1\nName: demoxyz\nVersion: 1\n")
    monkeypatch.syspath_prepend(str(tmp_path / "lib"))
    assert install_module.find_package_skills("demoxyz") == package / "_skills"


def test_a_project_whose_skills_are_all_closed_is_told_so(closed, tmp_path):
    folder, close = closed
    root = tmp_path / "project"
    root.mkdir()
    folder.rename(root / "skills")
    for name in ("closed", "greet"):
        close(root / "skills" / name)
    target = tmp_path / "target"
    target.mkdir()
    with pytest.warns(UserWarning, match="Skipping invalid skill 'closed'.*cannot be read"):
        assert not link_skills(str(root), target=str(target), copy=True)


def test_an_owner_whose_folder_may_not_be_opened_is_skipped(closed):
    folder, close = closed
    (folder.parent / "bob" / "wave").mkdir(parents=True)
    (folder.parent / "bob" / "wave" / "SKILL.md").write_text(GOOD.format(name="wave"), encoding="utf-8")
    close(folder)
    store = LocalSkillStore(root=folder.parent)
    for read in (store.list_info, lambda: LocalDirSource(folder.parent).search("greets")):
        with pytest.warns(UserWarning, match="Skipping unreadable folder .*alice"):
            assert [info.name for info in read()] == ["wave"]


def test_a_skill_is_written_and_read_as_utf_8_whatever_the_locale(tmp_path):
    code = (
        "import sys; from pathlib import Path; from skill.base import Skill, SkillMeta\n"
        "body = 'Say ' + chr(0x201c) + 'hello' + chr(0x201d)\n"
        "folder = Path(sys.argv[1])\n"
        "Skill(meta=SkillMeta(name='greet', description='Greets.'), body=body).write_to(folder)\n"
        "assert body.encode('utf-8') in (folder / 'SKILL.md').read_bytes()\n"
        "assert Skill.from_path(folder).body.strip() == body\n"
    )
    env = {**os.environ, "LC_ALL": "C", "PYTHONUTF8": "0", "PYTHONCOERCECLOCALE": "0"}
    done = subprocess.run([sys.executable, "-c", code, str(tmp_path / "greet")], env=env, capture_output=True, text=True)
    assert done.returncode == 0, done.stderr


def test_validate_says_what_is_wrong(skills):
    folder, message = skills
    assert any(re.search(message, issue) for issue in validate(str(folder / "bad")))


def test_validate_by_key_says_it_too(skills, monkeypatch):
    folder, message = skills
    create_module = importlib.import_module("skill.create")  # the package exports a function of this name
    monkeypatch.setattr(create_module, "LocalSkillStore", lambda: LocalSkillStore(root=folder.parent))
    assert any(re.search(message, issue) for issue in validate("alice/bad"))
    assert validate("alice/greet") == []
    assert all("Not a valid" in validate(key)[0] for key in ("alice/none", "alice/a\0b"))


def test_an_empty_metadata_key_is_no_metadata(tmp_path, recwarn):
    folder = tmp_path / "skills"
    (folder / "greet").mkdir(parents=True)
    text = "---\nname: greet\ndescription: Greets people.\nmetadata:\nallowed-tools:\n---\nSay hello.\n"
    (folder / "greet" / "SKILL.md").write_text(text, encoding="utf-8")
    target = tmp_path / "target"
    target.mkdir()
    assert list(link_skills(str(folder), target=str(target), copy=True)) == ["greet"]
    assert not recwarn.list
