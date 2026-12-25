"""A skill's section of a rules file that all skills share (Copilot, Gemini)."""

from pathlib import Path

import pytest

from skill.base import Skill, SkillMeta
from skill.install import agent_targets, install, uninstall
from skill.stores import LocalSkillStore
from skill.translate import translators

SHARED = {"copilot-instructions": ".github/copilot-instructions.md", "gemini-md": "GEMINI.md"}
HOSTS = {"copilot-instructions": "copilot", "gemini-md": "gemini"}
MINE = "# My own rules – tabs\n"
START, END = "<!-- skill:lint -->", "<!-- /skill:lint -->"


@pytest.fixture(params=sorted(SHARED))
def case(request, tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    store = LocalSkillStore(root=tmp_path / "store")
    for key in ("alice/lint", "bob/lint", "alice/greet"):
        put(store, key, f"{key} says: use ruff.")
    kw = dict(agent_targets=[request.param], project_dir=project, store=store)
    dest = project / SHARED[request.param]
    dest.parent.mkdir(exist_ok=True)
    return request.param, dest, store, kw


def put(store, key, body):
    if key in store:
        del store[key]
    name = key.split("/")[1]
    store[key] = Skill(meta=SkillMeta(name=name, description="Lint – rules"), body=body)


def read(path):
    return path.read_text(encoding="utf-8")


def edit(path, old, new):
    text = read(path)
    assert old in text
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


def test_a_section_edited_since_is_kept(case):
    target, dest, _, kw = case
    install("alice/lint", **kw)
    edit(dest, END, f"my own line\n{END}")
    before = read(dest)
    with pytest.raises(FileExistsError, match="edited.*force=True"):
        install("alice/lint", **kw)
    assert read(dest) == before
    install("alice/lint", force=True, **kw)
    assert "my own line" not in read(dest) and read(dest).count(START) == 1


def test_an_unedited_section_follows_the_skill_where_it_stands(case):
    _, dest, store, kw = case
    dest.write_text(MINE, encoding="utf-8")
    install("alice/lint", **kw)
    install("alice/greet", **kw)
    before = read(dest)
    install("alice/lint", **kw)
    assert read(dest) == before
    put(store, "alice/lint", "Use ruff 2.")
    install("alice/lint", **kw)
    after = read(dest)
    assert after.startswith(MINE) and "Use ruff 2." in after
    assert "alice/lint says" not in after and "alice/greet says" in after
    assert after.index(START) < after.index("<!-- skill:greet -->")


def test_edits_outside_the_section_do_not_count(case):
    _, dest, store, kw = case
    install("alice/lint", **kw)
    edit(dest, START, f"above\n{START}")
    edit(dest, END, f"{END}\nbelow")
    put(store, "alice/lint", "Use ruff 2.")
    install("alice/lint", **kw)
    text = read(dest)
    assert text.startswith("above\n") and text.endswith("\nbelow\n")
    assert "Use ruff 2." in text


def test_the_section_of_another_skill_with_the_same_name_is_kept(case):
    _, dest, _, kw = case
    install("alice/lint", **kw)
    before = read(dest)
    with pytest.raises(FileExistsError, match="another skill"):
        install("bob/lint", **kw)
    with pytest.warns(UserWarning, match="not an installation"):
        assert uninstall("bob/lint", **kw) == {}
    assert read(dest) == before


def old_section(dest, body):
    """What versions before the stamp wrote."""
    text = f"{START}\n## lint\n\n> Lint – rules\n\n{body}\n{END}\n"
    dest.write_text(MINE + "\n" + text, encoding="utf-8")


def test_a_section_of_an_earlier_version_is_refreshed(case):
    _, dest, store, kw = case
    old_section(dest, "alice/lint says: use ruff.")
    install("alice/lint", **kw)
    put(store, "alice/lint", "Use ruff 2.")  # known by its stamp from now on
    install("alice/lint", **kw)
    assert read(dest).startswith(MINE) and "Use ruff 2." in read(dest)


def test_a_section_with_no_stamp_and_another_text_is_kept(case):
    target, dest, _, kw = case
    old_section(dest, "who knows")
    before = read(dest)
    with pytest.raises(FileExistsError, match="force=True"):
        install("alice/lint", **kw)
    assert read(dest) == before
    assert uninstall("alice/lint", **kw) == {target: dest}  # named: it goes, as before
    assert read(dest) == MINE


def test_a_section_without_its_last_line_is_never_replaced(case):
    _, dest, _, kw = case
    install("alice/lint", **kw)
    edit(dest, END, "the rest of my file")
    before = read(dest)
    for force in (False, True):
        with pytest.raises(FileExistsError, match="/skill:lint"):
            install("alice/lint", force=force, **kw)
    assert uninstall("alice/lint", **kw) == {}
    assert read(dest) == before


def test_uninstall_for_the_host_removes_an_unedited_section_of_an_older_skill(case):
    target, dest, store, kw = case
    dest.write_text(MINE, encoding="utf-8")
    install("alice/lint", **kw)
    put(store, "alice/lint", "Use ruff 2.")
    kw = {**kw, "agent_targets": [HOSTS[target]]}
    assert uninstall("alice/lint", **kw) == {target: dest}
    assert read(dest) == MINE


def test_uninstall_for_the_host_keeps_an_edited_section(case):
    target, dest, _, kw = case
    install("alice/lint", **kw)
    edit(dest, END, f"my own line\n{END}")
    before = read(dest)
    with pytest.warns(UserWarning, match=f"agent_targets=\\['{target}'\\]"):
        assert uninstall("alice/lint", **{**kw, "agent_targets": [HOSTS[target]]}) == {}
    assert read(dest) == before


def test_bytes_that_are_no_utf8_stay_as_they_are(case):
    target, dest, _, kw = case
    dest.write_bytes(b"caf\xe9\n")
    install("alice/lint", **kw)
    install("alice/lint", **kw)
    assert dest.read_bytes().startswith(b"caf\xe9")
    edit_bytes = dest.read_bytes().replace(END.encode(), b"\xe9\n" + END.encode())
    dest.write_bytes(edit_bytes)
    with pytest.raises(FileExistsError, match="edited"):
        install("alice/lint", **kw)
    assert uninstall("alice/lint", **kw) == {target: dest}
    assert dest.read_bytes().strip() == b"caf\xe9"


def test_a_shared_file_that_cannot_be_read_does_not_stop_the_other_hosts(
    case, monkeypatch
):
    target, dest, _, kw = case
    dest.write_text(MINE, encoding="utf-8")
    read_text = Path.read_text

    def closed(self, *args, **kwargs):
        if self == dest:
            raise PermissionError(13, "Permission denied", str(self))
        return read_text(self, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", closed)
    hosts = [HOSTS[target], "claude-code"]
    with pytest.warns(UserWarning, match="could not be read"):
        assert set(install("alice/lint", **{**kw, "agent_targets": hosts})) == set(hosts)
    with pytest.warns(UserWarning, match="could not be read"):
        assert set(uninstall("alice/lint", **{**kw, "agent_targets": hosts})) == set(hosts)


def test_a_text_that_cannot_be_written_leaves_the_file_as_it_was(case, monkeypatch):
    target, dest, _, kw = case
    dest.write_text(MINE, encoding="utf-8")
    monkeypatch.setitem(
        translators._items, agent_targets[target].format, lambda s: "\ud800"
    )
    with pytest.raises(UnicodeEncodeError):
        install("alice/lint", **kw)
    assert read(dest) == MINE
