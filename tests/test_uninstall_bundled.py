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
