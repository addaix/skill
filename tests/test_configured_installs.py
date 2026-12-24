"""The installers do what the config says when they are not told."""

import sys

import pytest

import skill.config
from skill.base import Skill, SkillMeta
from skill.install import install, install_from_package, link_skills, uninstall
from skill.stores import LocalSkillStore

install_module = sys.modules["skill.install"]


@pytest.fixture
def place(tmp_path, monkeypatch):
    """A project, a home, a store with one skill, and a config that ``write`` fills."""
    home, project = tmp_path / "home", tmp_path / "project"
    home.mkdir()
    project.mkdir()
    monkeypatch.setattr(install_module.Path, "home", classmethod(lambda cls: home))
    (project / ".git").mkdir()
    monkeypatch.chdir(project)
    config = tmp_path / "config.toml"
    monkeypatch.setattr(skill.config, "config_path", lambda: config)
    store = LocalSkillStore(root=tmp_path / "store")
    store["alice/greet"] = Skill(
        meta=SkillMeta(name="greet", description="Say hello"), body="Hello."
    )

    class Place:
        kw = dict(store=store)
        project_dir = project
        in_home = home / ".claude/skills/greet"
        in_project = project / ".claude/skills/greet"
        source = tmp_path / "store/alice"
        write = staticmethod(config.write_text)

    return Place


def test_without_a_config_a_link_in_the_project(place):
    install("alice/greet", **place.kw)
    assert place.in_project.is_symlink() and not place.in_home.exists()


def test_the_configured_scope_and_method(place):
    place.write('default_scope = "global"\ninstall_method = "copy"\n')
    assert install("alice/greet", **place.kw) == {"claude-code": place.in_home}
    assert place.in_home.is_dir() and not place.in_home.is_symlink()
    assert not place.in_project.exists()
    assert uninstall("alice/greet", **place.kw) == {"claude-code": place.in_home}
    assert not place.in_home.exists()


def test_what_the_caller_says_wins(place):
    place.write('default_scope = "global"\ninstall_method = "copy"\n')
    install("alice/greet", scope="project", copy=False, **place.kw)
    assert place.in_project.is_symlink() and not place.in_home.exists()


def test_link_skills_and_packages_follow_the_config(place, tmp_path, monkeypatch):
    place.write('default_scope = "global"\ninstall_method = "copy"\n')
    made = link_skills(str(place.source), target=str(tmp_path / "skills"))
    assert not made["greet"].is_symlink()
    monkeypatch.setattr(install_module, "find_package_skills", lambda d: place.source)
    assert install_from_package("demo")["greet"] == {"claude-code": place.in_home}
    assert not place.in_home.is_symlink()


def test_a_named_project_is_the_scope(place, monkeypatch):
    place.write('default_scope = "global"\n')
    monkeypatch.setattr(install_module, "find_package_skills", lambda d: place.source)
    install_from_package("demo", project_dir=place.project_dir)
    assert place.in_project.is_symlink() and not place.in_home.exists()
    place.in_project.unlink()
    install("alice/greet", project_dir=place.project_dir, **place.kw)
    assert place.in_project.is_symlink() and not place.in_home.exists()
    uninstall("alice/greet", project_dir=place.project_dir, **place.kw)
    assert not place.in_project.is_symlink()


@pytest.mark.parametrize(
    "command, takes",
    [
        ("install", {"scope", "copy"}),
        ("install_from_package", {"scope", "copy"}),
        ("uninstall", {"scope"}),
        ("link_skills", {"copy"}),
    ],
)
def test_the_command_line_follows_the_config(monkeypatch, command, takes):
    import skill.__main__ as cli

    said = {}
    monkeypatch.setattr(cli, f"_{command}", lambda what, **kw: said.update(kw) or {})
    getattr(cli, command)("greet")
    assert {k: said[k] for k in takes} == dict.fromkeys(takes)
    told = {k: v for k, v in dict(scope="project", copy=True).items() if k in takes}
    getattr(cli, command)("greet", **told)
    assert {k: said[k] for k in takes} == told


def test_a_wrong_value_is_told_and_only_where_it_is_used(place):
    place.write('default_scope = "everywhere"\n')
    with pytest.raises(ValueError, match="default_scope.*'everywhere'"):
        install("alice/greet", **place.kw)
    install("alice/greet", scope="project", **place.kw)
