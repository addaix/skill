"""Creating a skill never replaces one that is there."""

from importlib import import_module

import pytest

from skill import __main__ as cli
from skill.create import create, scaffold
from skill.stores import LocalSkillStore


@pytest.fixture
def store(tmp_path):
    return LocalSkillStore(root=tmp_path / "skills")


def test_create_leaves_an_edited_skill_as_it_is(store):
    create("notes", description="Mine", body="Written by hand.", store=store)
    for more in ({}, {"description": "New", "body": "Another."}):
        with pytest.raises(FileExistsError, match="_local/notes exists already"):
            create("notes", store=store, **more)
    assert store["_local/notes"].body.strip() == "Written by hand."
    assert store["_local/notes"].meta.description == "Mine"


def test_the_same_name_is_free_under_another_owner_and_after_a_delete(store):
    create("notes", store=store)
    create("notes", owner="ada", store=store)
    del store["_local/notes"]
    create("notes", body="Again.", store=store)
    assert sorted(store) == ["_local/notes", "ada/notes"]


def test_the_command_says_so_in_one_line(store, monkeypatch):
    monkeypatch.setattr(import_module("skill.create"), "LocalSkillStore", lambda: store)
    cli.create("notes", body="Written by hand.")
    with pytest.raises(SystemExit, match="_local/notes exists already"):
        cli.create("notes")
    assert store["_local/notes"].body.strip() == "Written by hand."


def test_scaffold_leaves_a_folder_with_a_skill_as_it_is(tmp_path):
    path = scaffold("demo", path=tmp_path / "demo")
    (path / "SKILL.md").write_text(
        "---\nname: demo\ndescription: mine\n---\nBy hand.\n"
    )
    with pytest.raises(FileExistsError, match="has a SKILL.md already"):
        scaffold("demo", path=path)
    assert "By hand." in (path / "SKILL.md").read_text()


def test_scaffold_fills_an_empty_folder(tmp_path):
    (tmp_path / "demo").mkdir()
    assert (scaffold("demo", path=tmp_path / "demo") / "SKILL.md").is_file()


def test_scaffold_does_not_write_through_a_link(tmp_path):
    (tmp_path / "demo").mkdir()
    (tmp_path / "demo" / "SKILL.md").symlink_to(tmp_path / "elsewhere.md")
    with pytest.raises(FileExistsError):
        scaffold("demo", path=tmp_path / "demo")
    assert not (tmp_path / "elsewhere.md").exists()
