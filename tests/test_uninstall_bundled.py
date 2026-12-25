"""uninstall_bundled: what a package placed goes, and nothing else."""

import os
import shutil

import pytest

import skill.bundled as bundled
from skill import install_bundled, install_counts, uninstall_bundled


def package(root, name="demo_pkg", *, text="v1"):
    """A package that ships the skill ``alpha`` and the agent ``scout``."""
    data = root / name / "data"
    (data / "skills/alpha").mkdir(parents=True)
    (data / "agents").mkdir()
    (root / name / "__init__.py").write_text("")
    (data / "skills/alpha/SKILL.md").write_text(text)
    (data / "agents/scout.md").write_text(text)
    return data


@pytest.fixture
def data(tmp_path):
    return package(tmp_path / "site")


@pytest.fixture
def home(tmp_path):
    return tmp_path / "home"


@pytest.fixture(params=[False, True], ids=["links", "copies"])
def copy(request):
    return request.param


def actions(rows):
    return {r["name"]: r["action"] for r in rows}


def tree(root):
    """Every path under ``root``, links and hidden files included, not followed."""
    return sorted(
        os.path.relpath(os.path.join(folder, name), root)
        for folder, dirs, files in os.walk(root)
        for name in [*dirs, *files]
    )


def drop(data):
    """The package stops shipping both assets."""
    shutil.rmtree(data / "skills/alpha")
    (data / "agents/scout.md").unlink()


def test_what_was_placed_goes(data, home, copy):
    install_bundled(data, homes=[home], copy=copy)
    before = tree(home)
    rows = uninstall_bundled(data, homes=[home], dry_run=True)
    assert actions(rows) == {"alpha": "remove", "scout": "remove"}
    assert {r["method"] for r in rows} == {""} and tree(home) == before
    rows = uninstall_bundled(data, homes=[home])
    assert actions(rows) == {"alpha": "remove", "scout": "remove"}
    assert {r["method"] for r in rows} == {"copy" if copy else "symlink"}
    assert {r["kind"] for r in rows} == {"skill", "agent"}
    assert tree(home) == ["agents", "skills"]
    assert (data / "skills/alpha/SKILL.md").is_file()
    assert (data / "agents/scout.md").is_file()
    assert uninstall_bundled(data, homes=[home]) == []


def test_what_the_package_dropped_is_told_and_goes(data, home, copy):
    install_bundled(data, homes=[home], copy=copy)
    drop(data)
    (data / "skills/beta").mkdir()
    (data / "skills/beta/SKILL.md").write_text("beta")
    assert actions(install_bundled(data, homes=[home], copy=copy)) == {"beta": "install"}
    rows = install_bundled(data, homes=[home], copy=copy, orphans=True)
    assert actions(rows) == {"beta": "ok", "alpha": "orphan", "scout": "orphan"}
    assert install_counts(rows) == {"install": 0, "ok": 1, "conflict": 0, "orphan": 2}
    assert os.path.lexists(home / "skills/alpha")  # told only
    rows = uninstall_bundled(data, homes=[home], orphans=True)
    assert actions(rows) == {"alpha": "remove", "scout": "remove"}
    assert {r["reason"] for r in rows} == {"no longer shipped"}
    assert [p for p in tree(home) if "beta" not in p] == ["agents", "skills"]
    assert (home / "skills/beta/SKILL.md").read_text() == "beta"


def test_a_package_that_is_gone(data, home, copy):
    install_bundled(data, homes=[home], copy=copy)
    shutil.rmtree(data.parent)
    rows = uninstall_bundled(data, homes=[home], package="demo_pkg")
    assert actions(rows) == {"alpha": "remove", "scout": "remove"}
    assert tree(home) == ["agents", "skills"]


def test_copies_of_a_package_that_is_gone_stay_when_it_is_not_named(data, home):
    install_bundled(data, homes=[home], copy=True)
    before = tree(home)
    shutil.rmtree(data.parent)
    assert uninstall_bundled(data, homes=[home]) == []
    assert tree(home) == before


@pytest.mark.parametrize("dropped", [False, True])
def test_an_edited_copy_stays(data, home, dropped):
    install_bundled(data, homes=[home], copy=True)
    (home / "skills/alpha/notes.md").write_text("mine")
    (home / "agents/scout.md").write_text("mine")
    if dropped:
        drop(data)
    before = tree(home)
    rows = uninstall_bundled(data, homes=[home])
    assert {(r["action"], r["reason"]) for r in rows} == {
        ("conflict", "edited since it was installed")
    }
    assert tree(home) == before


def test_what_is_not_the_packages_stays(data, home, tmp_path):
    other = package(tmp_path / "site", "other_pkg", text="other")
    for name in ("alpha", "gamma"):
        shutil.copytree(data / "skills/alpha", home / "skills" / name)  # no marker
    (home / "agents").mkdir()
    (home / "agents/scout.md").symlink_to(other / "agents/scout.md")
    (home / "agents/gone.md").symlink_to(tmp_path / "nowhere.md")
    (home / "skills/nick").symlink_to(data / "skills/alpha", target_is_directory=True)
    before = tree(home)
    rows = uninstall_bundled(data, homes=[home])
    assert actions(rows) == {"alpha": "conflict", "scout": "conflict"}
    assert {r["reason"] for r in rows} == {"not placed by this package"}
    assert tree(home) == before


def test_a_copy_of_another_package_stays(data, home, tmp_path):
    other = package(tmp_path / "site", "other_pkg")
    install_bundled(other, homes=[home], copy=True)
    before = tree(home)
    assert set(actions(uninstall_bundled(data, homes=[home])).values()) == {"conflict"}
    drop(data)
    assert uninstall_bundled(data, homes=[home]) == []
    assert tree(home) == before


def test_a_copy_under_another_name_stays(data, home):
    """The marker names the asset: a folder that somebody renamed is theirs."""
    install_bundled(data, homes=[home], copy=True)
    (home / "skills/alpha").rename(home / "skills/mine")
    assert actions(uninstall_bundled(data, homes=[home])) == {"scout": "remove"}
    assert (home / "skills/mine/SKILL.md").is_file()


def test_a_home_that_links_into_the_package_is_left_alone(data, home):
    home.mkdir()
    for kind in ("skills", "agents"):
        (home / kind).symlink_to(data / kind, target_is_directory=True)
    before = tree(data)
    assert uninstall_bundled(data, homes=[home]) == []
    assert tree(data) == before


def test_a_link_into_a_throwaway_install_goes(data, home, tmp_path):
    old = package(tmp_path / "archive-v0/one")
    (home / "skills").mkdir(parents=True)
    (home / "skills/alpha").symlink_to(old / "skills/alpha", target_is_directory=True)
    assert actions(uninstall_bundled(data, homes=[home])) == {"alpha": "remove"}
    assert (old / "skills/alpha/SKILL.md").is_file()


@pytest.mark.skipif(os.name == "nt", reason="a loop of links")
def test_a_loop_of_links_does_not_stop_the_others(data, home):
    install_bundled(data, homes=[home])
    (home / "skills/alpha").unlink()
    for name in ("alpha", "loop"):
        (home / "skills" / name).symlink_to(home / "skills" / name)
    rows = uninstall_bundled(data, homes=[home])
    assert actions(rows) == {"alpha": "conflict", "scout": "remove"}


def test_a_failure_is_told_and_the_others_go_on(data, home, monkeypatch):
    install_bundled(data, homes=[home], copy=True)
    before = tree(home / "skills")
    rename = os.rename

    def refuse(a, b):
        if "alpha" in str(a):
            raise PermissionError("in use")
        rename(a, b)

    monkeypatch.setattr(os, "rename", refuse)
    with pytest.warns(UserWarning, match="alpha not removed"):
        rows = uninstall_bundled(data, homes=[home])
    assert actions(rows) == {"alpha": "error", "scout": "remove"}
    assert tree(home / "skills") == before


def test_what_cannot_be_cleaned_up_is_a_warning(data, home, monkeypatch):
    install_bundled(data, homes=[home], copy=True)

    def busy(*_, **__):
        raise PermissionError("in use")

    monkeypatch.setattr(shutil, "rmtree", busy)
    with pytest.warns(UserWarning, match="left behind"):
        rows = uninstall_bundled(data, homes=[home])
    assert actions(rows) == {"alpha": "remove", "scout": "remove"}
    assert not (home / "skills/alpha").exists()


def test_the_homes_are_those_of_the_machine_by_default(data, home, monkeypatch):
    install_bundled(data, homes=[home])
    monkeypatch.setattr(bundled, "claude_homes", lambda: [home])
    assert set(actions(uninstall_bundled(data)).values()) == {"remove"}


def link(at, to):
    at.parent.mkdir(parents=True, exist_ok=True)
    at.symlink_to(to, target_is_directory=not str(to).endswith(".md"))


@pytest.mark.parametrize("copy_first", [False, True])
def test_the_packages_own_folder_is_never_emptied(tmp_path, home, copy_first):
    """A home whose ``skills`` is the source itself, which may hold links and copies."""
    source = tmp_path / "repo"  # no package, and no folder named data
    for name in ("alpha", "shared"):
        (source / "skills" / name).mkdir(parents=True)
        (source / "skills" / name / "SKILL.md").write_text(name)
    link(source / "skills/beta", source / "skills/shared")
    if copy_first:
        (source / "__init__.py").write_text("")
        install_bundled(package(tmp_path / "site"), homes=[source], force=True, copy=True)
    link(home / "skills", source / "skills")
    before = tree(source)
    for homes in ([home], [source]):
        assert uninstall_bundled(source, homes=homes) == []
    assert tree(source) == before


def test_a_relative_link_in_a_checkout_stays(data, home, tmp_path):
    """Such as a project's ``.claude/skills/alpha`` that leads to its own package."""
    repo = tmp_path / "site"
    bridge = repo / ".claude/skills/alpha"
    link(bridge, os.path.join("..", "..", "demo_pkg", "data", "skills", "alpha"))
    link(home / "skills", bridge.parent)
    assert actions(uninstall_bundled(data, homes=[home])) == {"alpha": "conflict"}
    assert os.path.lexists(bridge)


def test_a_wrong_source_takes_nothing(data, home, tmp_path):
    """The home itself, or another home, given as the source."""
    other_home = tmp_path / "other"
    install_bundled(data, homes=[home, other_home])
    before = tree(home), tree(other_home)
    for source in (home, other_home):
        uninstall_bundled(source, homes=[home, other_home])
    assert (tree(home), tree(other_home)) == before


def test_a_persons_link_past_the_packages_own_link_stays(data, home, tmp_path):
    shutil.move(data / "skills/alpha", tmp_path / "real")
    link(data / "skills/alpha", tmp_path / "real")
    link(home / "skills/alpha", tmp_path / "real")
    assert actions(uninstall_bundled(data, homes=[home])) == {"alpha": "conflict"}
    (home / "skills/alpha").unlink()
    install_bundled(data, homes=[home])
    assert actions(uninstall_bundled(data, homes=[home])) == {
        "alpha": "remove",
        "scout": "remove",
    }


@pytest.mark.parametrize("wrong", ["demo_pkg", "demo_pkg/dta", "nowhere"])
def test_what_was_dropped_is_not_guessed_from_a_wrong_folder(data, home, wrong):
    install_bundled(data, homes=[home], copy=True)
    before = tree(home)
    source = data.parent.parent / wrong
    with pytest.raises(ValueError, match="no 'skills' or 'agents' folder"):
        uninstall_bundled(source, homes=[home], orphans=True)
    with pytest.raises(ValueError, match="no 'skills' or 'agents' folder"):
        install_bundled(source, homes=[home], orphans=True)
    assert tree(home) == before


@pytest.mark.parametrize("closed", ["skills", "skills/alpha"])
def test_what_is_closed_is_not_dropped(data, home, monkeypatch, closed):
    install_bundled(data, homes=[home], copy=True)
    before = tree(home)
    refuse(monkeypatch, data / closed)
    if closed == "skills":
        with pytest.raises(PermissionError):
            uninstall_bundled(data, homes=[home], orphans=True)
    else:
        assert uninstall_bundled(data, homes=[home], orphans=True) == []
    assert tree(home) == before


def refuse(monkeypatch, folder):
    """``folder`` cannot be read (modes do not stop every user, nor Windows)."""
    listdir, stat = os.listdir, type(folder).stat

    def closed_listdir(path="."):
        if str(path) == str(folder):
            raise PermissionError(13, "Permission denied", str(path))
        return listdir(path)

    def closed_stat(self, **kwargs):
        if folder in self.parents:
            raise PermissionError(13, "Permission denied", str(self))
        return stat(self, **kwargs)

    monkeypatch.setattr(os, "listdir", closed_listdir)
    monkeypatch.setattr(type(folder), "stat", closed_stat)


def test_a_closed_folder_is_told_and_the_others_go_on(data, home, tmp_path, monkeypatch):
    homes = [home, tmp_path / "second"]
    install_bundled(data, homes=homes)
    refuse(monkeypatch, home / "skills")
    with pytest.warns(UserWarning, match="skills not removed"):
        rows = uninstall_bundled(data, homes=homes)
    assert [(r["name"], r["action"]) for r in rows] == [
        ("skills", "error"),
        ("scout", "remove"),
        ("alpha", "remove"),
        ("scout", "remove"),
    ]
    drop(data)
    with pytest.warns(UserWarning):
        rows = install_bundled(data, homes=homes, orphans=True)
    assert [r["action"] for r in rows] == ["error"]


@pytest.mark.parametrize("dropped", [False, True])
def test_links_to_an_install_that_is_gone_go(data, home, tmp_path, dropped):
    """The package was in one environment, which was removed, and is in another now."""
    old = package(tmp_path / "py311")
    install_bundled(old, homes=[home])
    link(home / "skills/theirs", tmp_path / "py311/other_pkg/data/skills/theirs")
    shutil.rmtree(tmp_path / "py311")
    if dropped:
        drop(data)
        told = install_bundled(data, homes=[home], orphans=True)
        assert actions(told) == {"alpha": "orphan", "scout": "orphan"}
    rows = uninstall_bundled(data, homes=[home])
    assert actions(rows) == {"alpha": "remove", "scout": "remove"}
    assert tree(home) == ["agents", "skills", os.path.join("skills", "theirs")]


def test_a_link_to_another_install_that_is_there_stays(data, home, tmp_path):
    install_bundled(package(tmp_path / "elsewhere"), homes=[home])
    assert set(actions(uninstall_bundled(data, homes=[home])).values()) == {"conflict"}


@pytest.mark.parametrize("dropped", [False, True])
def test_copies_of_a_source_in_no_package_are_told(data, home, dropped):
    (data.parent / "__init__.py").unlink()
    install_bundled(data, homes=[home], copy=True)
    if dropped:
        drop(data)
    before = tree(home)
    for row in uninstall_bundled(data, homes=[home]):
        assert row["action"] == "conflict" and "in no package" in row["reason"]
        assert row["found"] == ("other" if dropped else "copy")
    assert len(uninstall_bundled(data, homes=[home], orphans=dropped)) == 2
    assert tree(home) == before


@pytest.mark.parametrize("name", ["other_pkg", "demo-pkg"])
def test_a_package_that_does_not_hold_the_source_is_refused(data, home, name):
    install_bundled(package(data.parent.parent, "other_pkg"), homes=[home], copy=True)
    before = tree(home)
    with pytest.raises(ValueError, match="that is 'demo_pkg'"):
        uninstall_bundled(data, homes=[home], package=name, orphans=True)
    shutil.rmtree(data.parent)
    with pytest.raises(ValueError, match="import package"):
        uninstall_bundled(data, homes=[home], package="demo-pkg")
    assert tree(home) == before


def test_a_folder_without_its_skill_file_is_no_longer_shipped(data, home):
    install_bundled(data, homes=[home], copy=True)
    (data / "skills/alpha/SKILL.md").unlink()  # a cache may keep the folder
    rows = uninstall_bundled(data, homes=[home], orphans=True)
    assert actions(rows) == {"alpha": "remove"}


def test_an_edited_orphan_says_so(data, home):
    install_bundled(data, homes=[home], copy=True)
    (home / "skills/alpha/SKILL.md").write_text("mine")
    drop(data)
    rows = install_bundled(data, homes=[home], orphans=True)
    assert {(r["action"], r["reason"]) for r in rows} == {
        ("orphan", "edited since it was installed"),
        ("orphan", "no longer shipped"),
    }


@pytest.mark.parametrize("how", ["relative", "user"])
def test_the_source_may_be_relative_or_in_the_users_folder(data, home, monkeypatch, how):
    install_bundled(data, homes=[home])
    site = data.parent.parent
    monkeypatch.chdir(site)
    monkeypatch.setenv("HOME", str(site))
    monkeypatch.setenv("USERPROFILE", str(site))
    source = "demo_pkg/data" if how == "relative" else "~/demo_pkg/data"
    rows = uninstall_bundled(source, homes=[home])
    assert set(actions(rows).values()) == {"remove"} and len(rows) == 2
