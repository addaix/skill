"""A skill's section of a rules file that all skills share (Copilot, Gemini)."""

import os
import sys
from pathlib import Path

import pytest

from skill.base import Skill, SkillMeta
from skill.install import agent_targets, install, install_from_package, uninstall
from skill.stores import LocalSkillStore
from skill.translate import translators

SHARED = {
    "copilot-instructions": ".github/copilot-instructions.md",
    "gemini-md": "GEMINI.md",
}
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
    target, *_ = case
    for named in (target, HOSTS[target]):
        with pytest.warns(UserWarning, match="lint") as told:
            assert uninstall("alice/lint", **{**kw, "agent_targets": [named]}) == {}
        assert not any(
            "uninstall(" in str(w.message) for w in told
        )  # it would not help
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


def close(monkeypatch, path):
    """``path`` cannot be read (modes do not stop every user, nor Windows)."""
    for name in ("read_text", "read_bytes"):

        def closed(self, *args, _read=getattr(Path, name), **kwargs):
            if self == path:
                raise PermissionError(13, "Permission denied", str(self))
            return _read(self, *args, **kwargs)

        monkeypatch.setattr(Path, name, closed)


def test_a_shared_file_that_cannot_be_read_does_not_stop_the_other_hosts(
    case, monkeypatch
):
    target, dest, _, kw = case
    dest.write_text(MINE, encoding="utf-8")
    close(monkeypatch, dest)
    hosts = [HOSTS[target], "claude-code"]
    with pytest.warns(UserWarning, match="could not be read"):
        assert set(install("alice/lint", **{**kw, "agent_targets": hosts})) == set(
            hosts
        )
    with pytest.warns(UserWarning, match="could not be read"):
        assert set(uninstall("alice/lint", **{**kw, "agent_targets": hosts})) == set(
            hosts
        )


def test_a_text_that_cannot_be_written_leaves_the_file_as_it_was(case, monkeypatch):
    target, dest, _, kw = case
    dest.write_text(MINE, encoding="utf-8")
    monkeypatch.setitem(
        translators._items, agent_targets[target].format, lambda s: "\ud800"
    )
    with pytest.raises(UnicodeEncodeError):
        install("alice/lint", **kw)
    assert read(dest) == MINE


@pytest.mark.parametrize("by_host", [False, True])
def test_what_is_around_a_section_outlives_it(case, by_host):
    target, dest, _, kw = case
    install("alice/lint", **kw)
    dest.write_text(f"above\n\n{read(dest)}\nbelow\n", encoding="utf-8")
    named = {**kw, "agent_targets": [HOSTS[target]]} if by_host else kw
    assert uninstall("alice/lint", **named) == {target: dest}
    assert read(dest).split() == ["above", "below"]


def test_text_between_a_stray_first_line_and_a_section_is_kept(case):
    """What is between the two first lines may be somebody's own."""
    target, dest, _, kw = case
    install("alice/lint", **kw)
    dest.write_text(f"{START}\nmy own text\n{read(dest)}", encoding="utf-8")
    before = read(dest)
    for force in (False, True):
        with pytest.raises(FileExistsError, match="is not known"):
            install("alice/lint", force=force, **kw)
    for named in (target, HOSTS[target]):
        with pytest.warns(UserWarning):
            assert uninstall("alice/lint", **{**kw, "agent_targets": [named]}) == {}
    assert read(dest) == before


@pytest.mark.parametrize("quoted", [START, END, "<!-- /skill:greet -->"])
def test_a_skill_with_such_a_line_of_its_own_is_not_written(case, quoted):
    _, dest, store, kw = case
    put(store, "alice/lint", f"Look for\n{quoted}\nin the file.")
    with pytest.raises(ValueError, match="quotes"):
        install("alice/lint", **kw)
    assert not dest.exists()


def test_a_text_may_speak_of_the_lines(case):
    """In the skill, and in what somebody wrote around it."""
    target, dest, store, kw = case
    mine = (
        f"The lint skill is between {START} and {END} below.\n"
        f"{START} opens it,\nand it is closed by {END}\n"
        f"{END} closes it,\nand it is opened by {START}\n"
    )
    dest.write_text(mine, encoding="utf-8")
    assert uninstall("alice/lint", **kw) == {}
    for version in ("1", "2"):
        put(store, "alice/lint", f"{version}: starts with {START} and ends with {END}.")
        install("alice/lint", **kw)
        assert f"\n{version}: starts" in read(dest) and read(dest).startswith(mine)
    assert uninstall("alice/lint", **kw) == {target: dest}
    assert read(dest) == mine


def test_a_byte_order_mark_does_not_hide_a_section(case):
    target, dest, _, kw = case
    install("alice/lint", **kw)
    dest.write_text("\ufeff" + read(dest), encoding="utf-8")
    before = read(dest)
    install("alice/lint", **kw)
    assert read(dest) == before


def test_an_indented_first_line_does_not_hide_a_section(case):
    target, dest, store, kw = case
    install("alice/lint", **kw)
    edit(dest, START, f"  {START}")
    put(store, "alice/lint", "Use ruff 2.")
    install("alice/lint", **kw)
    assert read(dest).count(START) == 1 and "Use ruff 2." in read(dest)
    assert uninstall("alice/lint", **kw) == {target: dest}


def test_a_zero_byte_does_not_make_a_text_utf16(case):
    target, dest, _, kw = case
    dest.write_bytes(b"one\0two\n")
    install("alice/lint", **kw)
    assert uninstall("alice/lint", **kw) == {target: dest}
    assert dest.read_bytes() == b"one\0two\n"


def test_what_is_left_keeps_its_indent(case):
    target, dest, _, kw = case
    dest.write_text("    code\n", encoding="utf-8")
    install("alice/lint", **kw)
    uninstall("alice/lint", **kw)
    assert read(dest) == "    code\n"


def test_line_ends_stay_as_they_are(case):
    _, dest, store, kw = case
    dest.write_bytes(b"one\r\ntwo\r\n")
    for body in ("Use ruff.", "Use ruff.", "Use ruff 2."):
        put(store, "alice/lint", body)
        install("alice/lint", **kw)  # known again, whatever its line ends
    data = dest.read_bytes()
    assert data.startswith(b"one\r\ntwo\r\n") and b"Use ruff 2." in data
    assert data.count(b"\n") == data.count(b"\r\n")
    uninstall("alice/lint", **kw)
    assert dest.read_bytes() == b"one\r\ntwo\r\n"
    dest.write_bytes(b"one\ntwo\r\n")
    install("alice/lint", **kw)
    assert dest.read_bytes().startswith(b"one\ntwo\n\n<!--")


@pytest.mark.parametrize(
    "text, encoding",
    [
        ("# mine\r\nmy rules\r\n", "utf-16"),
        ("# mine\r\nmy rules\r\n", "utf-16-le"),
        ("# mine\r\nmy rules\r\n", "utf-16-be"),
        ("\u89c4\u5219", "utf-16"),  # no zero byte
    ],
)
def test_a_file_in_utf16_is_left_alone(case, text, encoding):
    target, dest, _, kw = case
    before = text.encode(encoding)
    dest.write_bytes(before)
    with pytest.raises(ValueError, match="UTF-16"):
        install("alice/lint", **kw)
    assert uninstall("alice/lint", **kw) == {}
    with pytest.warns(UserWarning, match="UTF-8"):
        install("alice/lint", **{**kw, "agent_targets": [HOSTS[target]]})
    assert dest.read_bytes() == before


def test_uninstall_goes_on_after_a_shared_file_it_cannot_change(case, monkeypatch):
    target, dest, _, kw = case
    kw["agent_targets"] = [target, "claude-code"]
    install("alice/lint", **kw)
    with monkeypatch.context() as patched:
        close(patched, dest)
        with pytest.warns(UserWarning, match="could not be"):
            assert set(uninstall("alice/lint", **kw)) == {"claude-code"}
    dest.unlink()
    dest.mkdir()  # a folder of that name
    install("alice/lint", **{**kw, "agent_targets": ["claude-code"]})
    assert set(uninstall("alice/lint", **kw)) == {"claude-code"}


def test_uninstall_for_the_host_goes_on_after_a_file_it_cannot_change(
    case, monkeypatch
):
    target, dest, _, kw = case
    install("alice/lint", **kw)
    kw["agent_targets"] = [HOSTS[target], "claude-code"]
    with pytest.warns(UserWarning, match="twice"):
        install("alice/lint", **kw)
    write = Path.write_bytes

    def refuse(self, data):
        if self == dest:
            raise PermissionError(13, "Permission denied", str(self))
        return write(self, data)

    monkeypatch.setattr(Path, "write_bytes", refuse)
    with pytest.warns(UserWarning, match="could not be removed"):
        assert set(uninstall("alice/lint", **kw)) == {HOSTS[target], "claude-code"}
    assert START in read(dest)


@pytest.mark.skipif(os.name == "nt", reason="links")
def test_uninstall_for_the_host_edits_nothing_through_a_link(case, tmp_path):
    target, dest, _, kw = case
    install("alice/lint", **kw)
    canonical = dest.rename(tmp_path / "AGENTS.md")
    dest.symlink_to(canonical)
    before = read(canonical)
    assert uninstall("alice/lint", **{**kw, "agent_targets": [HOSTS[target]]}) == {}
    assert read(canonical) == before


@pytest.fixture
def package(case, tmp_path, monkeypatch):
    """Alice's skills, ``greet`` and ``lint``, as a package ships them."""
    module = sys.modules["skill.install"]
    folder = tmp_path / "store/alice"
    monkeypatch.setattr(module, "find_package_skills", lambda _: folder)


def test_the_others_of_a_package_are_installed(case, tmp_path, package):
    """An older section in the way of one skill stops nothing else."""
    target, dest, _, kw = case
    del kw["store"]
    kw["agent_targets"] = [target, "claude-code"]
    dest.write_text("<!-- skill:greet -->\nolder\n<!-- /skill:greet -->\n")
    with pytest.raises(FileExistsError) as told:
        install_from_package("demo", **kw)
    first, last = str(told.value).splitlines()
    assert first.startswith(f"Not installed: greet for {target}: ")
    assert last == f"Installed: greet for claude-code; lint for {target}, claude-code."
    assert "alice/lint says" in read(dest) and "older" in read(dest)
    for name in ("greet", "lint"):
        assert (tmp_path / "project/.claude/skills" / name).exists()
    installed = install_from_package("demo", force=True, **kw)
    assert installed.keys() == {"greet", "lint"} and "older" not in read(dest)
    assert all(set(at) == {target, "claude-code"} for at in installed.values())


def test_a_skill_of_a_package_that_does_not_fit_stops_nothing_else(
    case, tmp_path, package
):
    target, dest, store, kw = case
    del kw["store"]
    put(store, "alice/greet", START)
    kw["agent_targets"] = [target, "claude-code"]
    with pytest.raises(ValueError, match=f"greet for {target}: .*quotes"):
        install_from_package("demo", **kw)
    assert "alice/lint says" in read(dest)
    assert (tmp_path / "project/.claude/skills/greet").exists()


def test_a_target_that_cannot_be_written_stops_nothing_else(case, monkeypatch, package):
    """And what else was in the way is told too."""
    target, dest, store, kw = case
    del kw["store"]
    kw["agent_targets"] = [target, target, "claude-code", "codex"]
    module = sys.modules["skill.install"]
    link = module._create_link

    def refuse(source, dest, **kwargs):
        if ".claude" in Path(dest).parts:
            raise PermissionError(13, "Permission denied", str(dest))
        return link(source, dest, **kwargs)

    monkeypatch.setattr(module, "_create_link", refuse)
    with pytest.raises(OSError) as told:
        install_from_package("demo", **kw)
    assert not isinstance(told.value, FileExistsError)
    lines = str(told.value).splitlines()
    assert [line.split(": ")[1] for line in lines[:-1]] == [
        "greet for claude-code",
        "lint for claude-code",
    ]
    assert lines[-1].count(f"{target}, codex") == 2
    edit(dest, "<!-- /skill:greet -->", "mine\n<!-- /skill:greet -->")
    with pytest.raises(FileExistsError) as told:
        install_from_package("demo", **kw)
    assert [line.split(": ")[1] for line in str(told.value).splitlines()[:-1]] == [
        f"greet for {target}",
        "greet for claude-code",
        "lint for claude-code",
    ]
