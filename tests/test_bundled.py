"""install_bundled: idempotent, conflict-safe linking of a package's skills and agents."""

import os

import pytest

from skill import install_bundled


@pytest.fixture
def data(tmp_path):
    (tmp_path / "data/skills/alpha").mkdir(parents=True)
    (tmp_path / "data/skills/alpha/SKILL.md").write_text("alpha")
    (tmp_path / "data/agents").mkdir(parents=True)
    (tmp_path / "data/agents/scout.md").write_text("scout")
    return tmp_path / "data"


def actions(rows):
    return {r["name"]: r["action"] for r in rows}


def test_install_then_ok(data, tmp_path):
    home = tmp_path / "home"
    assert actions(install_bundled(data, homes=[home])) == {"alpha": "install", "scout": "install"}
    assert actions(install_bundled(data, homes=[home])) == {"alpha": "ok", "scout": "ok"}
    assert (home / "skills/alpha/SKILL.md").read_text() == "alpha"
    assert (home / "agents/scout.md").read_text() == "scout"


def test_foreign_file_is_a_conflict_and_left_alone(data, tmp_path):
    home = tmp_path / "home"
    (home / "skills").mkdir(parents=True)
    (home / "skills/alpha").mkdir()
    (home / "skills/alpha/mine.txt").write_text("keep")
    assert actions(install_bundled(data, homes=[home]))["alpha"] == "conflict"
    assert (home / "skills/alpha/mine.txt").read_text() == "keep"


def test_force_replaces_a_conflict(data, tmp_path):
    home = tmp_path / "home"
    (home / "skills/alpha").mkdir(parents=True)
    assert actions(install_bundled(data, homes=[home], force=True))["alpha"] == "install"
    assert (home / "skills/alpha/SKILL.md").read_text() == "alpha"


def test_dry_run_changes_nothing(data, tmp_path):
    home = tmp_path / "home"
    rows = install_bundled(data, homes=[home], dry_run=True)
    assert {r["action"] for r in rows} == {"install"}
    assert not home.exists()


def test_several_homes_and_copy_fallback(data, tmp_path, monkeypatch):
    def no_symlinks(*a, **k):
        raise OSError("no symlinks here")

    monkeypatch.setattr(os, "symlink", no_symlinks)
    homes = [tmp_path / "h1", tmp_path / "h2"]
    rows = install_bundled(data, homes=homes)
    assert {r["method"] for r in rows} == {"copy"} and len(rows) == 4
    assert {r["action"] for r in install_bundled(data, homes=homes)} == {"ok"}


def test_relative_source_dir_links_to_the_real_source(data, tmp_path, monkeypatch):
    """A relative source_dir must not leave a dangling, relative link (#43)."""
    home = tmp_path / "home"
    monkeypatch.chdir(data.parent)
    assert actions(install_bundled("data", homes=[home])) == {"alpha": "install", "scout": "install"}
    assert (home / "skills/alpha/SKILL.md").read_text() == "alpha"
    assert os.path.isabs(os.readlink(home / "skills/alpha"))
    assert actions(install_bundled("data", homes=[home])) == {"alpha": "ok", "scout": "ok"}


def test_a_dangling_link_at_the_name_is_replaced_without_force(data, tmp_path):
    """A link left by a removed environment holds nothing; it is not a conflict (#43)."""
    home = tmp_path / "home"
    (home / "skills").mkdir(parents=True)
    (home / "agents").mkdir(parents=True)
    (home / "skills/alpha").symlink_to(tmp_path / "gone-venv/data/skills/alpha")
    (home / "agents/scout.md").symlink_to(tmp_path / "gone-venv/data/agents/scout.md")
    assert actions(install_bundled(data, homes=[home])) == {"alpha": "install", "scout": "install"}
    assert (home / "skills/alpha/SKILL.md").read_text() == "alpha"
    assert (home / "agents/scout.md").read_text() == "scout"


def test_a_dangling_link_is_reported_as_install_under_dry_run(data, tmp_path):
    home = tmp_path / "home"
    (home / "skills").mkdir(parents=True)
    (home / "skills/alpha").symlink_to(tmp_path / "gone")
    rows = install_bundled(data, homes=[home], dry_run=True)
    assert actions(rows)["alpha"] == "install"
    assert (home / "skills/alpha").is_symlink()  # untouched


def test_rows_carry_kind_destination_method_reason(data, tmp_path):
    from skill import install_counts

    home = tmp_path / "home"
    rows = {r["name"]: r for r in install_bundled(data, homes=[home])}
    assert rows["alpha"]["kind"] == "skill" and rows["scout"]["kind"] == "agent"
    assert rows["alpha"]["destination"] == str(home / "skills/alpha")
    assert rows["scout"]["destination"] == str(home / "agents/scout.md")
    assert rows["alpha"]["method"] == "symlink" and rows["alpha"]["reason"] == "not present"
    again = install_bundled(data, homes=[home])
    assert {r["method"] for r in again} == {""} and {r["reason"] for r in again} == {"already linked"}
    assert install_counts(again) == {"install": 0, "ok": 2, "conflict": 0}


def test_reasons_for_conflict_replace_and_dry_run(data, tmp_path):
    home = tmp_path / "home"
    (home / "skills/alpha").mkdir(parents=True)
    rows = {r["name"]: r for r in install_bundled(data, homes=[home])}
    assert rows["alpha"]["reason"] == "something else there" and rows["alpha"]["method"] == ""
    forced = {r["name"]: r for r in install_bundled(data, homes=[home], force=True)}
    assert forced["alpha"]["reason"] == "replacing"
    dry = install_bundled(data, homes=[tmp_path / "h2"], dry_run=True)
    assert {r["method"] for r in dry} == {""}


def test_only_filters_and_rejects_unknown(data, tmp_path):
    home = tmp_path / "home"
    rows = install_bundled(data, homes=[home], only=["alpha"])
    assert [r["name"] for r in rows] == ["alpha"]
    assert not (home / "agents/scout.md").exists()
    with pytest.raises(ValueError, match="no bundled asset named 'nope'"):
        install_bundled(data, homes=[home], only=["alpha", "nope"])
    assert install_bundled(data, homes=[home], only=[]) == []


def test_only_accepts_a_bare_string_and_an_iterator(data, tmp_path):
    rows = install_bundled(data, homes=[tmp_path / "h1"], only="alpha")
    assert [r["name"] for r in rows] == ["alpha"]
    rows = install_bundled(data, homes=[tmp_path / "h2"], only=iter(["scout"]))
    assert [r["name"] for r in rows] == ["scout"]


def test_identical_copy_reason(data, tmp_path, monkeypatch):
    home = tmp_path / "home"
    monkeypatch.setattr(os, "symlink", lambda *a, **k: (_ for _ in ()).throw(OSError("no")))
    install_bundled(data, homes=[home])
    rows = install_bundled(data, homes=[home])
    assert {r["reason"] for r in rows} == {"identical copy"}


# --- addaix/skill#51: copy=, found, source ------------------------------------------


def test_copy_places_copies_and_a_second_run_is_ok(data, tmp_path):
    home = tmp_path / "home"
    rows = install_bundled(data, homes=[home], copy=True)
    assert {r["method"] for r in rows} == {"copy"}
    assert not (home / "skills/alpha").is_symlink()
    assert (home / "agents/scout.md").read_text() == "scout"
    again = install_bundled(data, homes=[home], copy=True)
    assert {(r["action"], r["reason"], r["found"]) for r in again} == {
        ("ok", "identical copy", "copy")
    }


def test_found_tells_a_link_elsewhere_from_different_content(data, tmp_path):
    home = tmp_path / "home"
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    (home / "skills").mkdir(parents=True)
    os.symlink(elsewhere, home / "skills/alpha", target_is_directory=True)
    (home / "agents").mkdir(parents=True)
    (home / "agents/scout.md").write_text("someone else's scout")
    rows = {r["name"]: r for r in install_bundled(data, homes=[home])}
    assert (rows["alpha"]["action"], rows["alpha"]["found"]) == ("conflict", "link")
    assert (rows["scout"]["action"], rows["scout"]["found"]) == ("conflict", "other")
    fresh = install_bundled(data, homes=[tmp_path / "fresh"], dry_run=True)
    assert {r["found"] for r in fresh} == {""}
    linked = install_bundled(data, homes=[tmp_path / "fresh2"])
    assert {r["found"] for r in install_bundled(data, homes=[tmp_path / "fresh2"])} == {"link"}
    assert {r["found"] for r in linked} == {""}


def test_rows_carry_the_source_path(data, tmp_path):
    rows = {r["name"]: r for r in install_bundled(data, homes=[tmp_path / "h"], dry_run=True)}
    assert rows["alpha"]["source"] == str((data / "skills/alpha").resolve())
    assert rows["scout"]["source"] == str((data / "agents/scout.md").resolve())
