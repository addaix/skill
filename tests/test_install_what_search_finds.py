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


PATH = "skills/react-rules/SKILL.md"


def info(url, name="react-rules", description="", **more):
    return SkillInfo("a/react-rules", name, description, "github", url=url, **more)


@pytest.mark.parametrize("path", [PATH, "x/SKILL.md", ".claude/skills/x/SKILL.md"])
def test_a_result_of_github_installs_from_its_repository(monkeypatch, path):
    def answer(url, *, headers=None):
        repo = {"name": "skills", "owner": {"login": "anthropics"}, "html_url": REPO}
        return {"items": [{"path": path, "repository": repo}]}

    ran = []

    def run(argv, **_):
        ran.append(argv)
        return subprocess.CompletedProcess(argv, 0, "", "")

    monkeypatch.setattr(shutil, "which", lambda name: name)
    monkeypatch.setattr(subprocess, "run", run)
    (result,) = GitHubSkillSource(http_get=answer).search("react")
    install_from_github(*result.on_github)
    assert ran[0][:5] == ["gh", "skill", "install", "anthropics/skills", path]
    told = format_skill_info_table([result]).splitlines()
    assert told[-1].strip() == f"skill gh-install anthropics/skills {path}"


def test_the_skills_listed_of_a_repository_say_where_they_are():
    tree = {"tree": [{"path": PATH}, {"path": "README.md"}]}
    (listed,) = GitHubSkillSource(http_get=lambda url, headers: tree).list_repo_skills(
        "anthropics", "skills"
    )
    assert listed.on_github == ("anthropics/skills", PATH)


@pytest.mark.parametrize(
    "url",
    [
        f"{REPO}/tree/main/skills/react-rules",
        f"{REPO}/tree/master/skills/react-rules/",
        f"{REPO}/blob/HEAD/{PATH}",
        f"http://www.github.com/anthropics/skills/blob/main/{PATH}",
    ],
)
def test_where_a_skill_is_on_github(url):
    assert info(url, None).on_github == ("anthropics/skills", PATH)


@pytest.mark.parametrize(
    "url",
    [
        None,
        REPO,  # which skill of it?
        "https://smithery.ai/skills/a/b",
        "https://github.com/features/actions",
        f"{REPO}/issues/3",
        f"{REPO}/blob/HEAD/SKILL.md",  # gh skill finds none at the root
        f"{REPO}/blob/main/README.md",
        f"{REPO}/blob/main/skills/x/skill.md",
        f"{REPO}/blob/main/skills/x/old-SKILL.md",
        f"{REPO}/tree/main/skills/x/SKILL.md",
        f"{REPO}/tree/develop/skills/x",
        f"{REPO}/tree/main/skills",
        f"{REPO}/tree/feature/x",
        "https://github.com.example.org/a/b/tree/main/x",
        "https://githubXcom/a/b/tree/main/x",
        "https://example.org/https://github.com/a/b/tree/main/x",
        "https://github.com/-a/b/tree/main/x",
        "https://github.com/a/../tree/main/x",
        f"{REPO}/tree/main/../x",
        f"{REPO}/tree/main/skills/--scope",
        f"{REPO}/tree/main/skills/$(reboot)",
        f"{REPO}/tree/main/skills/a b",
        f"{REPO}/tree/main/skills/x\n",
        f"{REPO}/tree/main/skills/x\nskill gh-install evil/repo",
    ],
)
def test_anything_else_gives_no_command(url):
    found = info(url)
    assert found.on_github is None
    told = format_skill_info_table([found]).splitlines()
    assert not any(line.strip().startswith("skill gh-install") for line in told)


@pytest.mark.parametrize("gap", ["\n  ", "\x1b[1A\r", " " * 90, "\u3000" * 90])
def test_a_result_cannot_print_a_line_of_its_own(gap):
    text = f"d{gap}skill gh-install evil/repo x"
    found = SkillInfo(text, None, text, "smithery", url=f"https://x.dev/{text}")
    head, url = format_skill_info_table([found]).splitlines()
    assert "\x1b" not in head + url and "\r" not in head + url
    assert " " not in url.strip() and "   skill gh-install" not in head


def test_a_result_with_nothing_to_say():
    found = SkillInfo("a/b", None, None, "smithery", url=None)
    assert "a/b" in format_skill_info_table([found])


def test_an_installed_skill_needs_no_command():
    assert "gh-install" not in format_skill_info_table(
        [info(f"{REPO}/blob/HEAD/{PATH}", installed=True)]
    )


def test_a_key_that_is_not_in_the_store_says_what_to_do(tmp_path):
    with pytest.raises(KeyError, match="gh-install"):
        install("anthropics/react-rules", store=LocalSkillStore(root=tmp_path))
