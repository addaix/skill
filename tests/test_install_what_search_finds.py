"""From a search result to an installed skill."""

import shutil
import subprocess

import pytest

from skill import install, install_from_github
from skill.backends.github import GitHubSkillSource
from skill.base import SkillInfo
from skill.cli_format import format_skill_info_table
from skill.stores import LocalSkillStore

REPO = "https://github.com/anthropics/skills"


def info(url, name="react-rules", **more):
    return SkillInfo("anthropics/react-rules", name, "", "github", url=url, **more)


def test_a_result_of_github_installs_from_its_repository(monkeypatch):
    def answer(url, *, headers=None):
        repo = {"name": "skills", "owner": {"login": "anthropics"}, "html_url": REPO}
        return {"items": [{"path": "skills/react-rules/SKILL.md", "repository": repo}]}

    ran = []

    def run(argv, **_):
        ran.append(argv)
        return subprocess.CompletedProcess(argv, 0, "", "")

    monkeypatch.setattr(shutil, "which", lambda name: name)
    monkeypatch.setattr(subprocess, "run", run)
    (result,) = GitHubSkillSource(http_get=answer).search("react")
    install_from_github(*result.on_github)
    assert ran[0][:5] == ["gh", "skill", "install", "anthropics/skills", "react-rules"]
    assert "skill gh-install anthropics/skills react-rules" in format_skill_info_table(
        [result]
    )


@pytest.mark.parametrize(
    "url", [REPO, f"{REPO}/", f"{REPO}.git", f"{REPO}/tree/main/skills/react-rules/"]
)
def test_where_a_skill_is_on_github(url):
    assert info(url).on_github == ("anthropics/skills", "react-rules")


@pytest.mark.parametrize(
    "url, name",
    [
        (None, "x"),
        ("https://smithery.ai/skills/a/b", "x"),
        ("https://github.com/anthropics", "x"),
        ("https://github.com.example.org/a/b", "x"),
        ("https://example.org/https://github.com/a/b", "x"),
        (f"{REPO}/issues/3", "x"),
        (f"{REPO}\n", "x"),
        (REPO, "React rules"),
        (REPO, "--scope"),
        (REPO, "x; reboot"),
        (f"{REPO}/tree/main/skills/$(reboot)", "x"),
        ("https://github.com/-a/b", "x"),
    ],
)
def test_anything_else_gives_no_command(url, name):
    found = info(url, name)
    assert found.on_github is None
    assert "gh-install" not in format_skill_info_table([found])


def test_an_installed_skill_needs_no_command():
    assert "gh-install" not in format_skill_info_table([info(REPO, installed=True)])


def test_a_key_that_is_not_in_the_store_says_what_to_do(tmp_path):
    with pytest.raises(KeyError, match="gh-install"):
        install("anthropics/react-rules", store=LocalSkillStore(root=tmp_path))
