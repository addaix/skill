"""Tests for skill.placement: detect a repository's method and migrate it."""

import os
import subprocess
from pathlib import Path

import pytest

from skill import placement as pl

PYPROJECT = """[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[project]
name = "demo-pkg"
version = "0.1.0"
"""

SKILL_MD = "---\nname: {name}\ndescription: Use for {name}.\n---\n\n# {name}\n"


def _git(root, *args):
    subprocess.run(
        ["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@t", *args],
        check=True,
        capture_output=True,
    )


def make_repo(
    tmp_path,
    *,
    location="skills",
    names=("demo-a", "demo-b"),
    pyproject=PYPROJECT,
    bridge=True,
    git=True,
):
    root = tmp_path / "demo-pkg"
    (root / "demo_pkg").mkdir(parents=True)
    (root / "demo_pkg" / "__init__.py").write_text("")
    (root / "pyproject.toml").write_bytes(pyproject.encode())  # no newline translation
    for name in names:
        d = root / location / name
        d.mkdir(parents=True)
        (d / "SKILL.md").write_text(SKILL_MD.format(name=name))
        (d / "references").mkdir()
        (d / "references" / "more.md").write_text("more")
        if bridge and location != ".claude/skills":
            link = root / ".claude" / "skills" / name
            link.parent.mkdir(parents=True, exist_ok=True)
            link.symlink_to(os.path.relpath(d, link.parent), target_is_directory=True)
    if git:
        _git(root, "init", "-q")
        _git(root, "add", "-A")
        _git(root, "commit", "-q", "-m", "init")
    return root


def _links(root):
    bridge = root / ".claude" / "skills"
    return {
        p.name: os.readlink(p).replace("\\", "/")
        for p in sorted(bridge.iterdir())
        if p.is_symlink()
    }


class TestDetect:
    def test_repo_skills(self, tmp_path):
        state = pl.detect_placement(make_repo(tmp_path))
        assert state.method == "repo-skills"
        assert state.package == "demo_pkg"
        assert state.backend == "hatch"
        assert state.skills == {
            "demo-a": ["skills/demo-a"],
            "demo-b": ["skills/demo-b"],
        }
        assert state.bridge == {
            "demo-a": "../../skills/demo-a",
            "demo-b": "../../skills/demo-b",
        }
        assert state.problems == []

    def test_package_data_skills(self, tmp_path):
        state = pl.detect_placement(
            make_repo(tmp_path, location="demo_pkg/data/skills")
        )
        assert state.method == "package-data-skills"

    def test_wheel_included_skills(self, tmp_path):
        pyproject = PYPROJECT + (
            '\n[tool.hatch.build.targets.wheel.force-include]\n"skills" = "demo_pkg/_skills"\n'
        )
        state = pl.detect_placement(make_repo(tmp_path, pyproject=pyproject))
        assert state.method == "wheel-included-skills"

    def test_claude_only(self, tmp_path):
        state = pl.detect_placement(make_repo(tmp_path, location=".claude/skills"))
        assert state.method == "claude-only"
        assert state.bridge == {"demo-a": "", "demo-b": ""}

    def test_none(self, tmp_path):
        assert pl.detect_placement(make_repo(tmp_path, names=())).method == "none"

    def test_duplicates_and_broken_links_are_problems(self, tmp_path):
        root = make_repo(tmp_path)
        dup = root / "demo_pkg" / "data" / "skills" / "demo-a"
        dup.mkdir(parents=True)
        (dup / "SKILL.md").write_text(SKILL_MD.format(name="demo-a"))
        (root / ".claude" / "skills" / "gone").symlink_to("../../skills/gone")
        state = pl.detect_placement(root)
        assert state.method == "mixed"
        assert any("2 places" in p for p in state.problems)
        assert any("broken link" in p for p in state.problems)

    def test_src_layout_package(self, tmp_path):
        root = make_repo(tmp_path, names=(), git=False)
        (root / "demo_pkg" / "__init__.py").unlink()
        (root / "demo_pkg").rmdir()
        (root / "src" / "demo_pkg").mkdir(parents=True)
        (root / "src" / "demo_pkg" / "__init__.py").write_text("")
        assert pl.detect_placement(root).package_dir == "src/demo_pkg"


class TestPlan:
    def test_plan_changes_nothing(self, tmp_path):
        root = make_repo(tmp_path)
        before = sorted(
            p.as_posix() for p in root.rglob("*") if ".git/" not in p.as_posix()
        )
        steps = pl.plan_migration(root, "package-data-skills")
        after = sorted(
            p.as_posix() for p in root.rglob("*") if ".git/" not in p.as_posix()
        )
        assert before == after
        assert [s.kind for s in steps] == ["move", "link", "move", "link"]
        assert str(steps[0]) == "move: skills/demo-a -> demo_pkg/data/skills/demo-a"

    def test_already_there_is_an_empty_plan(self, tmp_path):
        assert pl.plan_migration(make_repo(tmp_path), "repo-skills") == []

    def test_duplicates_are_refused(self, tmp_path):
        root = make_repo(tmp_path)
        dup = root / "demo_pkg" / "data" / "skills" / "demo-a"
        dup.mkdir(parents=True)
        (dup / "SKILL.md").write_text(SKILL_MD.format(name="demo-a"))
        with pytest.raises(ValueError, match="consolidate first"):
            pl.plan_migration(root, "repo-skills")

    def test_unknown_method_is_refused(self, tmp_path):
        with pytest.raises(ValueError, match="unknown placement method"):
            pl.plan_migration(make_repo(tmp_path), "plugin-marketplace")

    def test_setuptools_wheel_included_is_a_manual_step(self, tmp_path):
        pyproject = PYPROJECT.replace(
            "hatchling.build", "setuptools.build_meta"
        ).replace('"hatchling"', '"setuptools"')
        steps = pl.plan_migration(
            make_repo(tmp_path, pyproject=pyproject), "wheel-included-skills"
        )
        assert [s.kind for s in steps] == ["manual"]
        assert "find_packages" in steps[0].detail


class TestApply:
    def test_repo_skills_to_package_data_and_back(self, tmp_path):
        root = make_repo(tmp_path)
        steps, after = pl.apply_migration(root, "package-data-skills")
        assert after.method == "package-data-skills"
        assert not (root / "skills").exists()
        assert (
            root / "demo_pkg/data/skills/demo-a/references/more.md"
        ).read_text() == "more"
        assert _links(root)["demo-a"] == "../../demo_pkg/data/skills/demo-a"
        status = subprocess.run(
            ["git", "-C", str(root), "status", "--porcelain"],
            capture_output=True,
            text=True,
        ).stdout
        assert (
            "R  skills/demo-a/SKILL.md -> demo_pkg/data/skills/demo-a/SKILL.md"
            in status
        )

        _, back = pl.apply_migration(root, "repo-skills")
        assert back.method == "repo-skills"
        assert not (root / "demo_pkg" / "data").exists()
        assert _links(root)["demo-b"] == "../../skills/demo-b"

    def test_claude_only_to_repo_skills(self, tmp_path):
        root = make_repo(tmp_path, location=".claude/skills")
        _, after = pl.apply_migration(root, "repo-skills")
        assert after.method == "repo-skills"
        assert (root / "skills/demo-a/SKILL.md").is_file()
        assert _links(root) == {
            "demo-a": "../../skills/demo-a",
            "demo-b": "../../skills/demo-b",
        }

    def test_wheel_included_adds_then_removes_the_force_include(self, tmp_path):
        root = make_repo(tmp_path)
        steps, after = pl.apply_migration(root, "wheel-included-skills")
        assert [s.kind for s in steps] == ["pyproject"]
        assert after.method == "wheel-included-skills"
        text = (root / "pyproject.toml").read_text()
        assert (
            '[tool.hatch.build.targets.wheel.force-include]\n"skills" = "demo_pkg/_skills"'
            in text
        )

        _, back = pl.apply_migration(root, "repo-skills")
        assert back.method == "repo-skills"
        assert (root / "pyproject.toml").read_text() == PYPROJECT

    def test_force_include_with_other_entries_keeps_them(self, tmp_path):
        pyproject = PYPROJECT + (
            "\n[tool.hatch.build.targets.wheel.force-include]\n"
            '"skills" = "demo_pkg/_skills"\n"LICENSE" = "demo_pkg/LICENSE"\n'
            '\n[tool.pytest.ini_options]\nminversion = "6.0"\n'
        )
        root = make_repo(tmp_path, pyproject=pyproject)
        pl.apply_migration(root, "repo-skills")
        text = (root / "pyproject.toml").read_text()
        assert '"skills"' not in text
        assert '"LICENSE" = "demo_pkg/LICENSE"' in text
        assert "[tool.pytest.ini_options]" in text

    def test_outside_git_moves_plainly(self, tmp_path):
        root = make_repo(tmp_path, git=False)
        _, after = pl.apply_migration(root, "package-data-skills")
        assert after.method == "package-data-skills"


class TestCli:
    def test_placement_and_dry_run(self, tmp_path):
        from skill.__main__ import migrate_placement, placement

        root = make_repo(tmp_path)
        assert placement(str(root)).startswith("method: repo-skills")
        out = migrate_placement(str(root), to="package-data-skills")
        assert out.startswith("Dry run")
        assert (root / "skills" / "demo-a").is_dir()

    def test_apply(self, tmp_path):
        from skill.__main__ import migrate_placement

        root = make_repo(tmp_path)
        out = migrate_placement(str(root), to="package-data-skills", apply=True)
        assert "method: package-data-skills" in out
        assert not (root / "skills").exists()

    def test_bad_target_exits_cleanly(self, tmp_path):
        from skill.__main__ import migrate_placement

        with pytest.raises(SystemExit, match="unknown placement method"):
            migrate_placement(str(make_repo(tmp_path)), to="nowhere")


def test_files_naming_the_old_folder_are_listed_for_a_manual_update(tmp_path):
    root = make_repo(tmp_path, location="demo_pkg/data/skills", git=False)
    (root / "demo_pkg" / "install.py").write_text('SKILLS = "demo_pkg/data/skills"\n')
    _git(root, "init", "-q")
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "init")
    steps = pl.plan_migration(root, "repo-skills")
    manual = [s for s in steps if s.kind == "manual"]
    assert len(manual) == 1
    assert "demo_pkg/install.py" in manual[0].detail
    assert "SKILL.md" not in manual[0].detail


def _tree(root):
    return sorted(
        p.relative_to(root).as_posix() for p in root.rglob("*") if ".git" not in p.parts
    )


class TestRefusesBeforeChanging:
    """Every unsafe case is refused by the plan, so nothing moves (review findings)."""

    def _refused(self, root, to, match):
        before = _tree(root)
        with pytest.raises(ValueError, match=match):
            pl.apply_migration(root, to)
        assert _tree(root) == before

    def test_destination_exists(self, tmp_path):
        root = make_repo(tmp_path, location="demo_pkg/data/skills")
        (root / "skills" / "demo-a").mkdir(parents=True)
        (root / "skills" / "demo-a" / "notes.txt").write_text("keep")
        self._refused(root, "repo-skills", "skills/demo-a already exists")

    def test_real_non_skill_folder_where_a_bridge_link_goes(self, tmp_path):
        root = make_repo(tmp_path, bridge=False)
        (root / ".claude" / "skills" / "demo-b").mkdir(parents=True)
        (root / ".claude" / "skills" / "demo-b" / "x").write_text("x")
        self._refused(root, "package-data-skills", "demo-b is a real folder")

    def test_symlinked_skill_folder(self, tmp_path):
        root = make_repo(tmp_path, location="demo_pkg/data/skills")
        ext = tmp_path / "ext"
        ext.mkdir()
        (ext / "SKILL.md").write_text(SKILL_MD.format(name="ext"))
        (root / "demo_pkg/data/skills/ext").symlink_to(ext)
        self._refused(root, "repo-skills", "is a symlink")


class TestEdgeLayouts:
    def test_fixtures_and_other_packages_are_left_alone(self, tmp_path):
        root = make_repo(tmp_path)
        for d in ("tests/fixtures/skills/fake", "other_pkg/data/skills/other"):
            (root / d).mkdir(parents=True)
            (root / d / "SKILL.md").write_text(
                SKILL_MD.format(name=d.rsplit("/", 1)[1])
            )
        (root / "other_pkg" / "__init__.py").write_text("")
        state = pl.detect_placement(root)
        assert state.method == "repo-skills"
        assert sorted(state.others) == [
            "other_pkg/data/skills/other",
            "tests/fixtures/skills/fake",
        ]
        steps, after = pl.apply_migration(root, "package-data-skills")
        assert after.method == "package-data-skills"
        assert (root / "tests/fixtures/skills/fake/SKILL.md").is_file()
        assert any("left alone" in s.detail for s in steps if s.kind == "manual")

    def test_a_skill_holding_its_own_skills_folder_moves_whole(self, tmp_path):
        root = make_repo(tmp_path)
        inner = root / "skills/demo-a/examples/skills/inner"
        inner.mkdir(parents=True)
        (inner / "SKILL.md").write_text(SKILL_MD.format(name="inner"))
        assert "inner" not in pl.detect_placement(root).skills
        _, after = pl.apply_migration(root, "package-data-skills")
        assert after.method == "package-data-skills"
        assert (
            root / "demo_pkg/data/skills/demo-a/examples/skills/inner/SKILL.md"
        ).is_file()

    def test_gitignored_bridge_still_links(self, tmp_path):
        root = make_repo(tmp_path, bridge=False, git=False)
        (root / ".gitignore").write_text(".claude/\n")
        _git(root, "init", "-q")
        _git(root, "add", "-A")
        _git(root, "commit", "-q", "-m", "init")
        _, after = pl.apply_migration(root, "package-data-skills")
        assert _links(root)["demo-a"] == "../../demo_pkg/data/skills/demo-a"
        assert after.problems == []

    def test_a_problem_that_predates_the_move_does_not_fail_it(self, tmp_path):
        root = make_repo(tmp_path)
        (root / ".claude" / "skills" / "gone").symlink_to("../../skills/gone")
        _, after = pl.apply_migration(root, "package-data-skills")
        assert after.method == "package-data-skills"
        assert any("broken link" in p for p in after.problems)


class TestPyprojectEdits:
    @pytest.mark.parametrize(
        "entry",
        [
            "'skills' = 'demo_pkg/_skills'",
            '"skills/" = "demo_pkg/_skills"',
            '"skills" = "demo_pkg/_skills"  # copied at build',
        ],
    )
    def test_removal_handles_quoting_slashes_and_comments(self, tmp_path, entry):
        pyproject = (
            PYPROJECT + f"\n[tool.hatch.build.targets.wheel.force-include]\n{entry}\n"
        )
        root = make_repo(tmp_path, pyproject=pyproject)
        assert pl.detect_placement(root).method == "wheel-included-skills"
        steps, after = pl.apply_migration(root, "repo-skills")
        assert [s.kind for s in steps] == ["pyproject"]
        assert after.method == "repo-skills"
        assert (root / "pyproject.toml").read_text() == PYPROJECT

    def test_inline_table_is_a_manual_step_and_the_file_is_untouched(self, tmp_path):
        pyproject = PYPROJECT + (
            '\n[tool.hatch.build.targets.wheel]\nforce-include = { "skills" = "demo_pkg/_skills" }\n'
        )
        root = make_repo(tmp_path, pyproject=pyproject)
        steps, _ = pl.apply_migration(root, "repo-skills")
        assert [s.kind for s in steps] == ["manual"]
        assert (root / "pyproject.toml").read_text() == pyproject

    def test_dotted_key_add_is_a_manual_step_never_invalid_toml(self, tmp_path):
        pyproject = PYPROJECT + (
            '\n[tool.hatch.build.targets.wheel]\nforce-include."LICENSE" = "demo_pkg/LICENSE"\n'
        )
        root = make_repo(tmp_path, pyproject=pyproject)
        steps, _ = pl.apply_migration(root, "wheel-included-skills")
        assert [s.kind for s in steps] == ["manual"]
        assert (root / "pyproject.toml").read_text() == pyproject

    def test_crlf_is_kept(self, tmp_path):
        root = make_repo(tmp_path, pyproject=PYPROJECT.replace("\n", "\r\n"))
        pl.apply_migration(root, "wheel-included-skills")
        data = (root / "pyproject.toml").read_bytes()
        assert b"\r\n" in data and b"\n" not in data.replace(b"\r\n", b"")
        assert pl.detect_placement(root).method == "wheel-included-skills"


def test_moving_out_of_top_level_skills_lists_no_prose_files(tmp_path):
    root = make_repo(tmp_path, git=False)
    (root / "README.md").write_text("This package has many skills/ and abilities.\n")
    _git(root, "init", "-q")
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "init")
    assert [
        s for s in pl.plan_migration(root, "package-data-skills") if s.kind == "manual"
    ] == []
