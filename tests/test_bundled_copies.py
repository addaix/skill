"""install_bundled: copies that follow their package, and what is never replaced."""

import json
import os
import shutil
import warnings

import pytest

import skill.bundled as bundled
from skill import install_bundled, install_counts
from skill.bundled import MARKER
from skill.install import _create_link, install, uninstall
from skill.stores import LocalSkillStore
from skill.tree import files_digest, tree_files
from skill.wheel import NEVER_SHIPPED_DIRS, NEVER_SHIPPED_FILES


def package(root, name="demo_pkg", *, text="v1"):
    """A package that ships the skill ``alpha`` and the agent ``scout``."""
    data = root / name / "data"
    (data / "skills/alpha/scripts").mkdir(parents=True)
    (data / "agents").mkdir()
    (root / name / "__init__.py").write_text("")
    write(data, text)
    return data


def write(data, text):
    (data / "skills/alpha/SKILL.md").write_text(text)
    (data / "skills/alpha/scripts/run.py").write_text(f"print('{text}')")
    (data / "agents/scout.md").write_text(text)


@pytest.fixture
def data(tmp_path):
    return package(tmp_path / "site")


@pytest.fixture
def home(tmp_path):
    return tmp_path / "home"


def actions(rows):
    return {r["name"]: r["action"] for r in rows}


def leftovers(home):
    return [
        p.name
        for p in home.rglob("*")
        if ".skill-new-" in p.name or ".skill-old-" in p.name
    ]


def test_a_copy_follows_the_package(data, home):
    install_bundled(data, homes=[home], copy=True)
    write(data, "v2")
    rows = install_bundled(data, homes=[home], copy=True)
    assert {(r["action"], r["method"], r["reason"]) for r in rows} == {
        ("install", "copy", "replacing")
    }
    assert (home / "skills/alpha/SKILL.md").read_text() == "v2"
    assert (home / "agents/scout.md").read_text() == "v2"
    assert set(actions(install_bundled(data, homes=[home], copy=True)).values()) == {
        "ok"
    }
    assert leftovers(home) == []


def test_cache_files_do_not_make_a_copy_foreign(data, home):
    install_bundled(data, homes=[home], copy=True)
    for root in (home / "skills/alpha/scripts", data / "skills/alpha/scripts"):
        (root / "__pycache__").mkdir()
        (root / "__pycache__/run.pyc").write_text(str(root))
    (home / "skills/alpha/.DS_Store").write_text("x")
    assert set(actions(install_bundled(data, homes=[home])).values()) == {"ok"}
    write(data, "v2")
    assert set(actions(install_bundled(data, homes=[home])).values()) == {"install"}


def test_an_edited_copy_is_kept(data, home):
    install_bundled(data, homes=[home], copy=True)
    (home / "skills/alpha/SKILL.md").write_text("mine")
    (home / "agents/scout.md").write_text("mine")
    write(data, "v2")
    rows = install_bundled(data, homes=[home], copy=True)
    assert {(r["action"], r["reason"]) for r in rows} == {
        ("conflict", "edited since it was installed")
    }
    assert (home / "skills/alpha/SKILL.md").read_text() == "mine"
    assert (home / "agents/scout.md").read_text() == "mine"


def test_a_copy_of_another_package_is_kept(data, home, tmp_path):
    other = package(tmp_path / "site", "other_pkg", text="other")
    install_bundled(other, homes=[home], copy=True)
    assert set(actions(install_bundled(data, homes=[home])).values()) == {"conflict"}


def test_a_link_takes_the_place_of_an_older_copy(data, home):
    install_bundled(data, homes=[home], copy=True)
    write(data, "v2")
    assert {r["method"] for r in install_bundled(data, homes=[home])} == {"symlink"}
    assert sorted(p.name for p in (home / "agents").iterdir()) == ["scout.md"]


def test_a_failed_forced_update_leaves_what_was_there(data, home, monkeypatch):
    (home / "skills/alpha").mkdir(parents=True)
    (home / "skills/alpha/mine.txt").write_text("keep")

    def no_space(src, dest, **_):
        dest.mkdir()
        raise OSError("no space left")

    monkeypatch.setattr(shutil, "copytree", no_space)
    with pytest.warns(UserWarning, match="alpha not installed"):
        rows = install_bundled(data, homes=[home], copy=True, force=True)
    assert actions(rows) == {"alpha": "error", "scout": "install"}
    assert (home / "skills/alpha/mine.txt").read_text() == "keep"
    assert leftovers(home) == []
    assert install_counts(rows) == {"install": 1, "ok": 0, "conflict": 0, "error": 1}


def test_a_home_that_cannot_be_written_does_not_stop_the_others(data, home, tmp_path):
    blocked = tmp_path / "blocked"
    blocked.mkdir()
    (blocked / "skills").write_text("a file, not a folder")
    with pytest.warns(UserWarning, match="alpha not installed"):
        rows = install_bundled(data, homes=[blocked, home])
    assert [r["action"] for r in rows] == ["error", "install", "install", "install"]
    assert rows[0]["reason"] and rows[0]["method"] == ""


@pytest.mark.parametrize("force", [False, True])
def test_nothing_is_put_into_another_package(data, home, tmp_path, force):
    old = package(tmp_path / "old-checkout", text="old")
    shutil.rmtree(old / "agents")
    home.mkdir()
    (home / "skills").symlink_to(old / "skills", target_is_directory=True)
    (data / "skills/beta").mkdir()
    (data / "skills/beta/SKILL.md").write_text("beta")
    rows = install_bundled(data, homes=[home], force=force)
    assert actions(rows) == {
        "alpha": "conflict",
        "beta": "conflict",
        "scout": "install",
    }
    assert (old / "skills/alpha/SKILL.md").read_text() == "old"
    assert os.listdir(old / "skills") == ["alpha"]


def test_force_keeps_a_real_folder_of_a_linked_checkout(data, home, tmp_path):
    checkout = tmp_path / "checkout"
    (checkout / ".git").mkdir(parents=True)
    (checkout / "skills/alpha").mkdir(parents=True)
    (checkout / "skills/alpha/SKILL.md").write_text("source")
    home.mkdir()
    (home / "skills").symlink_to(checkout / "skills", target_is_directory=True)
    rows = install_bundled(data, homes=[home], force=True, only="alpha")
    assert actions(rows) == {"alpha": "conflict"}
    assert (checkout / "skills/alpha/SKILL.md").read_text() == "source"


def test_force_still_replaces_in_a_home_that_is_itself_a_checkout(data, home):
    (home / ".git").mkdir(parents=True)
    (home / "real/alpha").mkdir(parents=True)
    (home / "skills").symlink_to(home / "real", target_is_directory=True)
    rows = install_bundled(data, homes=[home], force=True, only="alpha")
    assert actions(rows) == {"alpha": "install"}


def test_a_home_linked_to_the_package_itself_is_left_alone(data, home):
    home.mkdir()
    (home / "skills").symlink_to(data / "skills", target_is_directory=True)
    rows = install_bundled(data, homes=[home], copy=True, force=True, only="alpha")
    assert actions(rows) == {"alpha": "ok"}
    assert sorted(os.listdir(data / "skills/alpha")) == ["SKILL.md", "scripts"]


@pytest.mark.parametrize(
    "cache", [".cache/uv/archive-v0/a1b2", ".cache/pipx/x", "Caches/pipx/x"]
)
def test_a_throwaway_install_is_copied(home, tmp_path, cache):
    data = package(tmp_path / cache)
    assert {r["method"] for r in install_bundled(data, homes=[home])} == {"copy"}
    lasting = package(tmp_path / "site", text="v2")
    assert {r["method"] for r in install_bundled(lasting, homes=[home])} == {"symlink"}


def test_a_folder_without_a_skill_file_is_no_skill(data, home):
    (data / "skills/__pycache__").mkdir()
    (data / "skills/shared").mkdir()
    (data / "skills/shared/notes.md").write_text("notes")
    assert set(actions(install_bundled(data, homes=[home]))) == {"alpha", "scout"}


@pytest.mark.skipif(os.name == "nt", reason="modes")
def test_a_read_only_package_is_copied_and_updated(data, home):
    for path in (
        data / "skills/alpha/SKILL.md",
        data / "skills/alpha/scripts",
        data / "skills/alpha",
    ):
        path.chmod(path.stat().st_mode & ~0o222)
    assert set(actions(install_bundled(data, homes=[home], copy=True)).values()) == {
        "install"
    }
    for path in (
        data / "skills/alpha",
        data / "skills/alpha/scripts",
        data / "skills/alpha/SKILL.md",
    ):
        path.chmod(0o755)
    write(data, "v2")
    assert set(actions(install_bundled(data, homes=[home], copy=True)).values()) == {
        "install"
    }
    assert leftovers(home) == []


def test_both_installers_know_each_others_copies(data, home):
    """``bundled`` is one file to copy, so it repeats what ``tree`` and ``wheel`` hold."""
    assert bundled.NOISE_FILES == NEVER_SHIPPED_FILES
    assert bundled.NOISE_DIRS == NEVER_SHIPPED_DIRS
    install_bundled(data, homes=[home], copy=True, only="alpha")
    copy = home / "skills/alpha"
    marker = json.loads((copy / bundled.MARKER).read_text())
    assert marker["digest"] == files_digest(tree_files(copy))
    write(data, "v2")
    _create_link(data / "skills/alpha", copy, copy=True)  # no FileExistsError
    assert (copy / "SKILL.md").read_text() == "v2"
    write(data, "v3")
    assert actions(install_bundled(data, homes=[home], only="alpha")) == {
        "alpha": "install"
    }
    assert (copy / "SKILL.md").read_text() == "v3"


def test_the_marker_names_no_path(data, home, tmp_path):
    install_bundled(data, homes=[home], copy=True)
    for marker in (
        home / "skills/alpha/.skill-install.json",
        home / "agents/.scout.md.skill-install.json",
    ):
        assert str(tmp_path) not in marker.read_text()
        assert json.loads(marker.read_text())["package"] == "demo_pkg"


@pytest.mark.parametrize("copy", [False, True])
def test_a_checkout_that_holds_the_package_is_never_replaced(home, copy):
    """The repository, cloned where its skill would go."""
    checkout = home / "skills/alpha"
    data = package(checkout, "alpha_pkg")
    (checkout / "work.txt").write_text("not committed")
    rows = install_bundled(data, homes=[home], force=True, copy=copy, only="alpha")
    assert actions(rows) == {"alpha": "conflict"}
    assert (checkout / "work.txt").read_text() == "not committed"


@pytest.mark.skipif(os.name == "nt", reason="modes")
def test_an_update_leaves_the_mode_of_a_hard_linked_file(data, home, tmp_path):
    tool = tmp_path / "cache-tool"
    tool.write_text("#!/bin/sh")
    tool.chmod(0o755)
    install_bundled(data, homes=[home], copy=True)
    (home / "skills/alpha/.venv").mkdir()
    os.link(tool, home / "skills/alpha/.venv/tool")
    write(data, "v2")
    assert actions(install_bundled(data, homes=[home], copy=True))["alpha"] == "install"
    assert tool.stat().st_mode & 0o777 == 0o755


def test_links_in_a_users_folder_are_not_followed(data, home):
    mine = home / "skills/alpha"
    mine.mkdir(parents=True)
    for name in ("a", "b"):
        (mine / name).symlink_to(".", target_is_directory=True)
    assert actions(install_bundled(data, homes=[home]))["alpha"] == "conflict"


def test_a_linked_folder_of_the_package_is_copied_once(data, home, tmp_path):
    (tmp_path / "shared").mkdir()
    (tmp_path / "shared/notes.md").write_text("notes")
    (data / "skills/alpha/shared").symlink_to(
        tmp_path / "shared", target_is_directory=True
    )
    install_bundled(data, homes=[home], copy=True)
    assert (home / "skills/alpha/shared/notes.md").is_file()
    assert actions(install_bundled(data, homes=[home], copy=True))["alpha"] == "ok"


@pytest.mark.skipif(os.name == "nt", reason="a loop of links")
def test_a_loop_of_links_does_not_stop_the_others(data, home):
    (home / "skills").mkdir(parents=True)
    (home / "skills/alpha").symlink_to(home / "skills/alpha")
    rows = install_bundled(data, homes=[home])
    assert actions(rows)["scout"] == "install"


def test_copies_of_sources_outside_a_package_are_not_confused(home, tmp_path):
    for name in ("a", "b"):
        (tmp_path / name / "skills/alpha").mkdir(parents=True)
        (tmp_path / name / "skills/alpha/SKILL.md").write_text(name)
        rows = install_bundled(tmp_path / name, homes=[home], copy=True)
    assert actions(rows) == {"alpha": "conflict"}
    assert (home / "skills/alpha/SKILL.md").read_text() == "a"


def test_an_identical_folder_without_a_marker_stays_the_users(data, home):
    shutil.copytree(data / "skills/alpha", home / "skills/alpha")
    assert actions(install_bundled(data, homes=[home], only="alpha")) == {"alpha": "ok"}
    assert not (home / "skills/alpha" / bundled.MARKER).exists()
    write(data, "v2")
    rows = install_bundled(data, homes=[home], only="alpha")
    assert actions(rows) == {"alpha": "conflict"}


def test_what_cannot_be_cleaned_up_is_a_warning(data, home, monkeypatch):
    install_bundled(data, homes=[home], copy=True)
    write(data, "v2")

    def busy(*_, **__):
        raise PermissionError("in use")

    monkeypatch.setattr(shutil, "rmtree", busy)
    with pytest.warns(UserWarning, match="left behind"):
        rows = install_bundled(data, homes=[home], copy=True, only="alpha")
    assert actions(rows) == {"alpha": "install"}
    assert (home / "skills/alpha/SKILL.md").read_text() == "v2"


def test_a_history_kept_in_a_copy_is_an_edit(data, home):
    install_bundled(data, homes=[home], copy=True, only="alpha")
    (home / "skills/alpha/.git").mkdir()
    write(data, "v2")
    rows = install_bundled(data, homes=[home], copy=True, only="alpha")
    assert rows[0]["reason"] == "edited since it was installed"


def test_links_into_a_throwaway_install_give_way(home, tmp_path):
    old = package(tmp_path / "archive-v0/one")
    (home / "skills").mkdir(parents=True)
    (home / "skills/alpha").symlink_to(old / "skills/alpha", target_is_directory=True)
    new = package(tmp_path / "archive-v0/two", text="v2")
    for source, text in ((old, "v1"), (new, "v2")):
        rows = install_bundled(source, homes=[home], only="alpha")
        assert (rows[0]["action"], rows[0]["method"]) == ("install", "copy")
        assert (home / "skills/alpha/SKILL.md").read_text() == text


def test_a_package_with_a_data_module_is_known_by_its_own_name(data):
    (data / "__init__.py").write_text("")
    assert bundled._package_of(data / "skills/alpha") == "demo_pkg"


def test_another_process_that_was_faster_is_no_failure(data, home, monkeypatch):
    rename = os.rename

    def late(a, b):
        if ".skill-new-" in str(a) and not os.path.lexists(b):
            shutil.copytree(data / "skills/alpha", b)
            raise OSError("Directory not empty")
        rename(a, b)

    monkeypatch.setattr(os, "rename", late)
    rows = install_bundled(data, homes=[home], copy=True, only="alpha")
    assert actions(rows) == {"alpha": "install"}
    assert leftovers(home) == []


def test_a_checkout_behind_a_link_is_not_written_to(data, home, tmp_path):
    """Its own identical folder is no copy of ours, now or after an update."""
    checkout = tmp_path / "checkout"
    (checkout / ".git").mkdir(parents=True)
    shutil.copytree(data / "skills", checkout / "skills")
    before = sorted(checkout.rglob("*"))
    home.mkdir(exist_ok=True)
    (home / "skills").symlink_to(checkout / "skills", target_is_directory=True)
    install_bundled(data, homes=[home], only="alpha")
    write(data, "v2")
    install_bundled(data, homes=[home], only="alpha", force=True)
    assert sorted(checkout.rglob("*")) == before
    assert (checkout / "skills/alpha/SKILL.md").read_text() == "v1"


def test_the_package_is_found_however_the_home_is_spelled(tmp_path):
    home = tmp_path / "home"
    data = package(home / "skills/alpha", "alpha_pkg")
    if not (tmp_path / "HOME").exists():
        pytest.skip("a file system that tells cases apart")
    rows = install_bundled(data, homes=[tmp_path / "HOME"], force=True, only="alpha")
    assert actions(rows) == {"alpha": "conflict"}
    assert (data / "skills/alpha/SKILL.md").is_file()


def test_the_package_name_is_not_that_of_a_data_folder(tmp_path):
    src = tmp_path / "far/one/two/data/skills/alpha"
    src.mkdir(parents=True)
    for folder in ("far", "far/one/two/data", "far/one/two/data/skills"):
        (tmp_path / folder / "__init__.py").write_text("")
    assert bundled._package_of(src) is None
    (tmp_path / "far/one/two/__init__.py").write_text("")
    assert bundled._package_of(src) == "two"


def test_linking_skills_leaves_another_packages_copy(data, home, tmp_path):
    install_bundled(data, homes=[home], copy=True, only="alpha")
    other = package(tmp_path / "other", "other_pkg", text="other")
    with pytest.raises(FileExistsError):
        _create_link(other / "skills/alpha", home / "skills/alpha", copy=True)
    write(data, "v2")
    _create_link(data / "skills/alpha", home / "skills/alpha", copy=True)
    assert (home / "skills/alpha/SKILL.md").read_text() == "v2"


@pytest.mark.skipif(os.name == "nt" or not os.geteuid(), reason="modes")
def test_a_folder_that_cannot_be_read_counts_as_an_edit(data, home):
    install_bundled(data, homes=[home], copy=True, only="alpha")
    closed = home / "skills/alpha/mine"
    closed.mkdir()
    (closed / "notes").write_text("mine")
    closed.chmod(0)
    write(data, "v2")
    rows = install_bundled(data, homes=[home], copy=True, only="alpha")
    closed.chmod(0o700)
    assert rows[0]["reason"] == "edited since it was installed"
    assert (closed / "notes").read_text() == "mine"


def test_links_of_a_package_to_its_own_folder_have_an_end(data, home):
    for name in "abcdef":
        (data / "skills/alpha" / name).symlink_to(".", target_is_directory=True)
    for expected in ("install", "ok"):
        rows = install_bundled(data, homes=[home], copy=True, only="alpha")
        assert actions(rows) == {"alpha": expected}


def test_a_second_run_writes_nothing(data, home):
    for copy in (False, True):
        install_bundled(data, homes=[home], copy=copy)
        before = {p: p.lstat().st_mtime_ns for p in home.rglob("*")}
        assert set(
            actions(install_bundled(data, homes=[home], copy=copy)).values()
        ) == {"ok"}
        assert {p: p.lstat().st_mtime_ns for p in home.rglob("*")} == before


def test_what_was_there_is_named_when_it_cannot_be_put_back(data, home, monkeypatch):
    install_bundled(data, homes=[home], copy=True, only="alpha")
    write(data, "v2")
    rename = os.rename

    def taken(a, b):
        if ".skill-old-" not in str(b):
            raise OSError("in the way")
        rename(a, b)

    monkeypatch.setattr(os, "rename", taken)
    with pytest.warns(UserWarning, match="is now at"):
        rows = install_bundled(data, homes=[home], copy=True, only="alpha")
    assert actions(rows) == {"alpha": "error"}


def update_bundled(src, home):
    install_bundled(src.parent.parent, homes=[home], copy=True, only=src.name)


def update_linked(src, home):
    try:
        _create_link(src, home / "skills" / src.name, copy=True)
    except FileExistsError:
        pass


@pytest.mark.parametrize("update", [update_bundled, update_linked])
@pytest.mark.parametrize("added", [".git", "scripts/.git", "scripts/.hg", "linked"])
def test_neither_installer_drops_what_was_added(data, home, tmp_path, update, added):
    install_bundled(data, homes=[home], copy=True, only="alpha")
    mine = home / "skills/alpha" / added
    if added == "linked":
        (tmp_path / "elsewhere").mkdir()
        mine.symlink_to(tmp_path / "elsewhere", target_is_directory=True)
    else:
        mine.mkdir(parents=True)
        (mine / "HEAD").write_text("x")
    write(data, "v2")
    update(data / "skills/alpha", home)
    assert mine.exists()
    assert (home / "skills/alpha/SKILL.md").read_text() == "v1"


@pytest.mark.parametrize("update", [update_bundled, update_linked])
def test_a_history_is_kept_when_the_source_has_one_too(data, home, update):
    source = data / "skills/alpha"
    (source / ".git").mkdir()
    (source / ".git/HEAD").write_text("theirs")
    update(source, home)
    mine = home / "skills/alpha/.git"
    assert not mine.exists()  # it is not copied
    mine.mkdir()
    (mine / "HEAD").write_text("mine")
    write(data, "v2")
    update(source, home)
    assert (mine / "HEAD").read_text() == "mine"


def test_a_source_with_its_own_history_is_refreshed(home, tmp_path):
    src = tmp_path / "alpha"
    (src / ".git").mkdir(parents=True)
    (src / ".git/HEAD").write_text("x")
    for text in ("v1", "v2"):
        (src / "SKILL.md").write_text(text)
        update_linked(src, home)
        assert (home / "skills/alpha/SKILL.md").read_text() == text


def test_a_copy_is_refreshed_from_the_project_of_its_package(data, home, tmp_path):
    """First from the wheel, then from the checkout, whose skills lie beside the package."""
    install_bundled(data, homes=[home], copy=True, only="alpha")
    project = tmp_path / "project/skills/alpha"
    project.mkdir(parents=True)
    (project / "SKILL.md").write_text("v2")
    update_linked(project, home)
    assert (home / "skills/alpha/SKILL.md").read_text() == "v2"


@pytest.mark.parametrize("marked", [True, False])
def test_uninstall_keeps_a_copy_with_a_history(tmp_path, marked):
    source = tmp_path / "store/me/alpha"
    source.mkdir(parents=True)
    (source / "SKILL.md").write_text("---\nname: alpha\ndescription: d\n---\n")
    where = {
        "agent_targets": ["claude-code"],
        "project_dir": tmp_path / "project",
        "store": LocalSkillStore(tmp_path / "store"),
    }
    where["project_dir"].mkdir()
    install("me/alpha", copy=True, **where)
    copy = tmp_path / "project/.claude/skills/alpha"
    (copy / ".git").mkdir()
    if not marked:
        (copy / MARKER).unlink()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        uninstall("me/alpha", **where)
    assert (copy / ".git").is_dir()


def test_a_refusal_names_the_history(data, home):
    update_linked(data / "skills/alpha", home)
    (home / "skills/alpha/.git").mkdir()
    write(data, "v2")
    with pytest.raises(FileExistsError, match="holds a .git"):
        _create_link(data / "skills/alpha", home / "skills/alpha", copy=True)


def test_a_refusal_to_replace_a_link_names_no_history(data, home, tmp_path):
    (tmp_path / "checkout/.git").mkdir(parents=True)
    (home / "skills").mkdir(parents=True)
    link = home / "skills/alpha"
    link.symlink_to(tmp_path / "checkout", target_is_directory=True)
    with pytest.raises(FileExistsError) as refusal:
        _create_link(data / "skills/alpha", link, copy=True)
    assert "would be lost" not in str(refusal.value)


def test_a_source_that_is_a_submodule_is_copied_once(home, tmp_path):
    source = tmp_path / "alpha"
    source.mkdir()
    (source / "SKILL.md").write_text("v1")
    (source / ".git").write_text("gitdir: elsewhere")
    update_linked(source, home)
    before = (home / "skills/alpha").stat().st_ino
    update_linked(source, home)
    assert (home / "skills/alpha").stat().st_ino == before


def test_a_broken_marker_is_somebody_elses(data, home):
    update_linked(data / "skills/alpha", home)
    marker = home / "skills/alpha" / MARKER
    marker.write_text(json.dumps(json.loads(marker.read_text()) | {"package": []}))
    write(data, "v2")
    with pytest.raises(FileExistsError):
        _create_link(data / "skills/alpha", home / "skills/alpha", copy=True)
