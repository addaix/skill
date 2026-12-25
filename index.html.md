# skill

AI Agent Skill Search and Management

Manage [Agent Skills](https://agentskills.io) (SKILL.md files) across multiple AI coding agents — Claude Code, Cursor, GitHub Copilot, Windsurf, and more.

## Install

```default
pip install skill
```

## Quick Start

```python
from skill import search, create, install, validate

# Create a skill locally
skill = create("my-skill", description="My custom coding rules")

# Validate it
issues = validate("/path/to/skill-dir")

# Search for skills
results = search("react best practices", local_only=True)
# (without local_only: a result with `on_github` installs with install_from_github(*result.on_github))

# Install to an agent target
install("_local/my-skill", agent_targets=["claude-code"], scope="project")
# built-in targets: claude-code, codex, cursor, copilot, gemini, cline, windsurf (all link the SKILL.md folder;
# codex, cursor, copilot, gemini and cline share <project>/.agents/skills, so one install serves them all)
# rules-file translations, if you want them: cursor-rules, copilot-instructions, windsurf-rules, cline-rules, gemini-md
```

### Link skills from a project

If a project ships skills (in `.claude/skills/`, `{pkg}/data/skills/`, or a
dedicated folder), you can symlink them all into your agent’s skills directory
in one shot:

```python
from skill import link_skills

# Point at a project root — it finds the skills automatically
link_skills("/path/to/my-project")

# Or point at the skills folder directly
link_skills("/path/to/my-project/my_pkg/data/skills")

# Symlink into a specific target instead of ~/.claude/skills
link_skills("/path/to/my-project", target="/other/project/.claude/skills")
```

Each skill is validated before linking — invalid skills are skipped with a
warning. The target directory is also checked to ensure it’s a recognized
skills directory.

### Specialise a core skill without copying it

A generic **core** skill (say `dates-core`) and a client’s **specialisation** of it stay separate: the specialisation’s folder holds a small `overlay.yaml`, and `skill layer-render` writes its `SKILL.md` from the core’s current text plus the overlay (and copies the core’s `references/`, `scripts/`, `assets/` beside it, so the folder travels alone). Re-render, and every improvement to the core flows in.

```yaml
# acme-dates/overlay.yaml
name: acme-dates
description: Date reasoning for Acme's reports. Use instead of dates-core in this repository.
core: dates-core                 # a skill name (looked up in ~/.claude/skills) or a path
set:                             # values for the core's declared extension points
  date-order: day first (DMY)
items:
  - {id: ACME-1, kind: add, text: "A fiscal week starts on Saturday.",
     reason: "Acme counts weeks from Saturday.", class: instance, forwarded: not-needed}
  - {id: ACME-2, kind: override, rule: DC-2, text: "**DC-2** Undated entries are next year's; say so.",
     reason: "Acme plans ahead.", class: instance, forwarded: not-needed}
```

```default
skill layer-render acme-dates/    # writes acme-dates/SKILL.md (stamped GENERATED)
skill layer-check acme-dates/     # current | stale | broken | hand-edited | unrendered
```

The render also writes `.skill-layer.json` beside the `SKILL.md`: the core’s name and fingerprint, and the files copied from it, so the next render can remove those the core dropped. Commit it with the rest of the folder. `skill install` (unless forced) and `skill uninstall` leave a layer’s own folder alone. A layer rendered by an earlier version has no such file yet, so it reads `stale` once and is not protected until you render it again.

The core addresses its variation points by key: an `## Extension points` table (key, default, meaning) and rule IDs (a rule line starting `**DC-2**`). The model reads one rendered document with no contradictions, rather than a core and an override side by side. The lint refuses an unknown key or a target that vanished from the core, and warns on a quote anchor (fragile) and on a `class: mechanic` item not sent upstream (`forwarded`). `skill validate` checks, in a skill whose `## Extension points` section holds a table (a layer core), that rule IDs are unique outside code fences and that the table has the key | default | meaning shape; other skills are not checked. The SKILL.md host does not apply a `frontmatter:` block, and its lint says so. See `skill.layer`.

The engine itself is host-agnostic, in `skill.overlay`, so another renderer with the same base-plus-overlay design (a role agent rendered from a base and a project’s overlay, say) can build on `apply`, `lint`, `apply_frontmatter` and `stamp`. A renderer with its own copy of this design can swap it for these functions and keep its output. Its own parts go in as keyword arguments: `additions_heading`, `item_format`, `limits` (`max_active_items`, `widening_fields`: a `frontmatter:` change that widens one of them is held until it carries `approved_by`), `finding` (what the lint makes of each problem: another shape, code or level, or `None` to leave it out), `verbatim` and `tidy` (an override exactly as written; what to do with the body after a removal, such as `drop_empty_bullets`), and the `marker` and `comment` of its GENERATED line. A version after the name in the marker may change: `mytool 0.2` recognises what `mytool 0.1` wrote.

### CLI

```default
skill create my-skill --description "My custom coding rules"
skill search "react best practices" --local-only
skill validate ./my-skill/
skill list-skills
skill install _local/my-skill --agent-targets claude-code
skill install-from-package some-distribution --scope global   # the skills an installed package ships
skill gh-install owner/repo skill-name --scope user            # a GitHub-published skill, via `gh skill`
skill link-skills /path/to/project
skill link-skills /path/to/project --target ~/.claude/skills --force
skill check-wheel-skills dist/my_pkg-0.1.0-py3-none-any.whl     # skills/ shipped once, as my_pkg/_skills
```

Without `--scope` and `--copy`, `install`, `install-from-package`, `uninstall` and (for the method) `link-skills` follow `default_scope` (`"project"` or `"global"`) and `install_method` (`"symlink"` or `"copy"`) in `config.toml`, in the folder `skill.config.config_dir()`; without them, a link in the project. A `--project-dir` without `--scope` means that project.

To ship a package’s top-level `skills/` inside its wheel too (the `wheel-included-skills` method), add `[tool.hatch.build.targets.wheel.force-include]` with `"skills" = "my_pkg/_skills"` to `pyproject.toml` and check each build with `skill check-wheel-skills`. Users then run `skill install-from-package my-pkg` (for an editable install it reads the project’s `skills/` in place).

### Shell completion

Enable tab completion for all `skill` commands:

```bash
skill install-completion
```

This detects your shell (bash/zsh) and adds the registration line to your
shell config (`~/.bashrc` or `~/.zshrc`). Restart your shell or `source` the
config file to activate.

If you prefer to set it up manually:

```bash
# Add to your shell config:
eval "$(register-python-argcomplete skill)"
```

The first time you run any `skill` command without completion set up, you’ll
see a one-time hint reminding you to run `skill install-completion`.

## Skills

This package ships agent skills you can install into any agent host with
[`gh skill`](https://cli.github.com/manual/gh_skill) (don’t have it?
[install gh](https://cli.github.com/)):

```bash
gh skill install thorwhalen/skill skill-package-setup --agent claude-code
gh skill install thorwhalen/skill skill-build
gh skill install thorwhalen/skill skill-enable
gh skill install thorwhalen/skill skill-docs
gh skill install thorwhalen/skill skill-manage
gh skill install thorwhalen/skill skill-sync
```

| Skill                 | Use it when…                                                                               |
|-----------------------|--------------------------------------------------------------------------------------------|
| `skill-manage`        | searching, listing, inspecting, or installing/uninstalling skills across agents            |
| `skill-enable`        | shipping a package’s skills via `pip install` and deciding which to ship                   |
| `skill-package-setup` | deciding where a package’s skills live and making them `gh skill`-installable (maintainer) |
| `skill-build`         | authoring skills for a package by analyzing its code, tests, and docs (developer)          |
| `skill-docs`          | documenting a project’s skills in its README (developer)                                   |
| `skill-sync`          | keeping skills in sync with the source code they document (developer)                      |

These are dev/maintainer skills, so they’re not bundled in the wheel — install
them with `gh skill` as above. See `skill-package-setup` for the layout policy
this repo follows (real files in `skills/`, relative symlinks in `.claude/skills/`).

### Where should a package’s skills live?

Four named placement methods (`repo-skills`, the default; `package-data-skills`; `wheel-included-skills`; and the additive `plugin-marketplace`), with their pros and cons for maintainers, users and agents, and the questions that decide between them: [misc/docs/skill-placement-guide.md](). To see what a repository does and move it to another method:

```bash
skill placement .                                    # the method in use, and any problem
skill migrate-placement . --to package-data-skills   # dry run; add --apply to do it
```

Packages can also install their own GitHub-published skills programmatically via
[`skill.install_from_github(repo, names, agent='claude-code', pin=None)`](),
a thin wrapper over the `gh skill` CLI (GitHub CLI 2.90 or later). Pass `pin='v1.2.0'` (a tag or a commit SHA) for a reproducible install that `gh skill update` leaves alone.

`skill` does not try to be an installer for every host: `gh skill` and [`npx skills`](https://github.com/vercel-labs/skills) cover dozens of hosts, with pinning and lockfiles. What they do not do is check a skill: `npx skills add` installs a skill whose `name` is invalid. Run `skill validate` before either.

## Plugin System

`skill` has a registry-based plugin architecture with four extension points:

| Registry          | What it holds                        | Import                                    |
|-------------------|--------------------------------------|-------------------------------------------|
| **Agent targets** | Where agents expect skills installed | `from skill.install import agent_targets` |
| **Translators**   | SKILL.md → target format converters  | `from skill.translate import translators` |
| **Backends**      | Remote skill sources for search      | `from skill.search import backends`       |
| **Validators**    | Pluggable validation rules           | `from skill.create import validators`     |

Register at runtime:

```python
from skill.install import agent_targets, AgentTarget

agent_targets.register(
    "my-host",
    AgentTarget(
        name="my-host",
        global_path="{home}/.my-host/skills/{name}",
        project_path="{project}/.my-host/skills/{name}",
        format="skill.md",
    ),
)
```

Or via entry points in your `pyproject.toml`:

```toml
[project.entry-points."skill.agent_targets"]
my-host = "my_package:my_host_target"
```

See [Plugin System Documentation]() for full details on contracts, interfaces, and built-in registrations.
