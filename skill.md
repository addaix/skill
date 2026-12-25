> built 2026-12-25 04:24 UTC from 5bd9f33 (master) · skill 0.1.56. Details: build_info.json

# index.html.md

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


# api.html.md

# API reference

| [`skill`](_autosummary/skill.html.md#module-skill)   | AI Agent Skill Search and Management.   |
|-----------------------------------------------------------------------|-----------------------------------------|


# _autosummary/skill.html.md

# skill

AI Agent Skill Search and Management.

Simple usage:

```default
from skill import search, install, create, list_skills, validate

# Search for skills
results = search('react best practices', local_only=True)

# Create a new skill locally
skill = create('my-skill', description='My custom skill')

# Validate a skill
issues = validate('/path/to/skill-dir')
```

Plugin registries:

```default
from skill.install import agent_targets
from skill.translate import translators
from skill.search import backends
from skill.create import validators
```

### Functions

| [`list_skills`](_autosummary/skill.html.md#skill.list_skills)(\*[, agent_target, scope])   | List locally installed skills, optionally filtered by agent target.    |
|-------------------------------------------------------------------------------------------|------------------------------------------------------------------------|
| [`show`](_autosummary/skill.html.md#skill.show)(key)                                | Read and return a skill by its canonical key.                          |
| [`sources`](_autosummary/skill.html.md#skill.sources)()                                | List registered search backends with their name, homepage, and status. |

### skill.list_skills(`*`, agent_target=None, scope='all')

List locally installed skills, optionally filtered by agent target.

```pycon
>>> isinstance(list_skills(), list)
True
```

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`SkillInfo`](_autosummary/skill.base.html.md#skill.base.SkillInfo)]

### skill.show(key)

Read and return a skill by its canonical key.

Raises KeyError if the skill is not found locally.

* **Return type:**
  [`Skill`](_autosummary/skill.base.html.md#skill.base.Skill)

### skill.sources()

List registered search backends with their name, homepage, and status.

```pycon
>>> isinstance(sources(), list)
True
```

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)]

### Modules

| [`ai`](_autosummary/skill.ai.html.md#module-skill.ai)                                             | Optional AI facade for semantic search and LLM-powered features.                         |
|-----------------------------------------------------------------------------------------------------------------|------------------------------------------------------------------------------------------|
| [`backends`](_autosummary/skill.backends.html.md#module-skill.backends)                                 | Backend protocols and local filesystem backend.                                          |
| [`base`](_autosummary/skill.base.html.md#module-skill.base)                                         | Core data model and SKILL.md parsing.                                                    |
| [`bundled`](_autosummary/skill.bundled.html.md#module-skill.bundled)                                   | Link a package's bundled skills and agents into one or more Claude homes.                |
| [`cli_format`](_autosummary/skill.cli_format.html.md#module-skill.cli_format)                             | Terminal-friendly formatting for CLI output.                                             |
| [`completion`](_autosummary/skill.completion.html.md#module-skill.completion)                             | Shell completion setup and diagnostics.                                                  |
| [`config`](_autosummary/skill.config.html.md#module-skill.config)                                     | Configuration management via platformdirs and TOML.                                      |
| [`create`](_autosummary/skill.create.html.md#skill.create)(name, \*[, description, body, owner, ...]) | Create a new skill and store it locally; `FileExistsError` if the store has it.          |
| [`install`](_autosummary/skill.install.html.md#skill.install)(key, \*[, agent_targets, scope, ...])    | Install a skill into one or more agent target directories.                               |
| [`layer`](_autosummary/skill.layer.html.md#module-skill.layer)                                       | Layer a specialisation over a core skill: core + keyed overlay -> one rendered SKILL.md. |
| [`overlay`](_autosummary/skill.overlay.html.md#module-skill.overlay)                                   | The overlay engine: a markdown base plus a keyed overlay, applied and linted.            |
| [`placement`](_autosummary/skill.placement.html.md#module-skill.placement)                               | Detect a repository's skill placement method, and move it to another one.                |
| [`profiles`](_autosummary/skill.profiles.html.md#module-skill.profiles)                                 | Per-host validation profiles for SKILL.md, and a YAML-safety check.                      |
| [`registry`](_autosummary/skill.registry.html.md#module-skill.registry)                                 | Generic plugin registry with entry point discovery.                                      |
| [`search`](_autosummary/skill.search.html.md#skill.search)(query, \*[, max_results, local_only, ...]) | Search for skills across local index and remote backends.                                |
| [`stores`](_autosummary/skill.stores.html.md#module-skill.stores)                                     | Storage layer: LocalSkillStore and SourcedSkillStore via dol.                            |
| [`translate`](_autosummary/skill.translate.html.md#module-skill.translate)                               | Format translators: SKILL.md <-> agent-specific formats.                                 |
| [`tree`](_autosummary/skill.tree.html.md#module-skill.tree)                                         | The files of a skill folder and one digest over them, for whoever copies skills.         |
| [`util`](_autosummary/skill.util.html.md#module-skill.util)                                         | Pure helpers with zero internal imports.                                                 |
| [`wheel`](_autosummary/skill.wheel.html.md#module-skill.wheel)                                       | The `wheel-included-skills` placement method: a tested build recipe.                     |


# _autosummary/skill.ai.html.md

# skill.ai

Optional AI facade for semantic search and LLM-powered features.

All imports are lazy. This module works without any AI dependencies —
it gracefully degrades when providers are not installed.

### Functions

| [`chat`](_autosummary/skill.ai.html.md#skill.ai.chat)(prompt, \*[, system, model, temperature])   | Send a chat completion request to the configured AI provider.   |
|---------------------------------------------------------------------------------------------------|-----------------------------------------------------------------|
| [`is_ai_available`](_autosummary/skill.ai.html.md#skill.ai.is_ai_available)()                                | Check if an AI provider is available.                           |

### skill.ai.chat(prompt, `*`, system=None, model=None, temperature=0.0)

Send a chat completion request to the configured AI provider.

Provider resolution order: aisuite -> anthropic -> openai.

Raises ImportError with actionable install instructions if no
provider is available.

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### skill.ai.is_ai_available()

Check if an AI provider is available.

Returns True if any supported provider can be imported and
an API key is configured (or detectable from environment).

```pycon
>>> isinstance(is_ai_available(), bool)
True
```

* **Return type:**
  [`bool`](https://docs.python.org/3/builtins/functions.html#bool)


# _autosummary/skill.backends.html.md

# skill.backends

Backend protocols and local filesystem backend.

### Classes

| [`LocalDirSource`](_autosummary/skill.backends.html.md#skill.backends.LocalDirSource)(root)            | SkillSource backed by an arbitrary local directory of skills.   |
|----------------------------------------------------------------------------------|-----------------------------------------------------------------|
| [`SkillSource`](_autosummary/skill.backends.html.md#skill.backends.SkillSource)(\*args, \*\*kwargs) | Read-only source of skills (e.g., GitHub, local directory).     |

### *class* skill.backends.LocalDirSource(root)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

SkillSource backed by an arbitrary local directory of skills.

Useful for testing and for local skill packages (e.g. a git checkout).
The directory should contain `owner/name/SKILL.md` structure.

```pycon
>>> import tempfile
>>> from skill.base import Skill, SkillMeta
>>> d = Path(tempfile.mkdtemp())
>>> (d / 'alice' / 'greet').mkdir(parents=True)
>>> Skill(meta=SkillMeta(name='greet', description='Say hi'), body='Hi!').write_to(d / 'alice' / 'greet')
>>> src = LocalDirSource(d)
>>> src.name
'local'
>>> 'alice/greet' in src
True
>>> src['alice/greet'].meta.name
'greet'
```

#### search(query, `*`, max_results=10)

Keyword search over skill names and descriptions.

```pycon
>>> import tempfile
>>> from skill.base import Skill, SkillMeta
>>> d = Path(tempfile.mkdtemp())
>>> (d / 'bob' / 'python-lint').mkdir(parents=True)
>>> Skill(meta=SkillMeta(name='python-lint', description='Lint Python code'), body='...').write_to(d / 'bob' / 'python-lint')
>>> src = LocalDirSource(d)
>>> results = src.search('python')
>>> len(results) > 0
True
>>> results[0].name
'python-lint'
```

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`SkillInfo`](_autosummary/skill.base.html.md#skill.base.SkillInfo)]

### *class* skill.backends.SkillSource(\*args, \*\*kwargs)

Bases: [`Protocol`](https://docs.python.org/3/library/typing.html#typing.Protocol)

Read-only source of skills (e.g., GitHub, local directory).

`__iter__` and `__len__` are deliberately omitted — remote sources
may not support enumeration.

### Modules

| [`awesome_list`](_autosummary/skill.backends.awesome_list.html.md#module-skill.backends.awesome_list)       | Awesome-claude-skills curated list backend for skill discovery.   |
|--------------------------------------------------------------------------------------------------------|-------------------------------------------------------------------|
| [`composio`](_autosummary/skill.backends.composio.html.md#module-skill.backends.composio)               | Composio backend for skill discovery and fetching.                |
| [`github`](_autosummary/skill.backends.github.html.md#module-skill.backends.github)                   | GitHub backend for skill discovery and fetching.                  |
| [`skillsdirectory`](_autosummary/skill.backends.skillsdirectory.html.md#module-skill.backends.skillsdirectory) | SkillsDirectory backend for skill discovery and fetching.         |
| [`smithery`](_autosummary/skill.backends.smithery.html.md#module-skill.backends.smithery)               | Smithery backend for skill discovery and fetching.                |


# _autosummary/skill.backends.awesome_list.html.md

# skill.backends.awesome_list

Awesome-claude-skills curated list backend for skill discovery.

### Classes

| [`AwesomeListSource`](_autosummary/skill.backends.awesome_list.html.md#skill.backends.awesome_list.AwesomeListSource)(\*[, http_get])   | SkillSource backed by the awesome-claude-skills curated list.   |
|--------------------------------------------------------------------------------------|-----------------------------------------------------------------|

### *class* skill.backends.awesome_list.AwesomeListSource(`*`, http_get=None)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

SkillSource backed by the awesome-claude-skills curated list.

Fetches and parses the README from
`github.com/travisvn/awesome-claude-skills`.

```pycon
>>> src = AwesomeListSource()
>>> src.name
'awesome-list'
```

#### search(query, `*`, max_results=10)

Search the curated list for skills matching *query*.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`SkillInfo`](_autosummary/skill.base.html.md#skill.base.SkillInfo)]


# _autosummary/skill.backends.composio.html.md

# skill.backends.composio

Composio backend for skill discovery and fetching.

### Classes

| [`ComposioSkillSource`](_autosummary/skill.backends.composio.html.md#skill.backends.composio.ComposioSkillSource)(\*[, token, http_get])   | SkillSource backed by the Composio API (v3).   |
|-----------------------------------------------------------------------------------------------|------------------------------------------------|

### *class* skill.backends.composio.ComposioSkillSource(`*`, token=None, http_get=None)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

SkillSource backed by the Composio API (v3).

Requires a `COMPOSIO_API_KEY` environment variable or explicit *token*.

```pycon
>>> src = ComposioSkillSource(token="my-key")
>>> src.name
'composio'
```

#### search(query, `*`, max_results=10)

Search Composio for tools matching *query*.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`SkillInfo`](_autosummary/skill.base.html.md#skill.base.SkillInfo)]


# _autosummary/skill.backends.github.html.md

# skill.backends.github

GitHub backend for skill discovery and fetching.

### Classes

| [`GitHubSkillSource`](_autosummary/skill.backends.github.html.md#skill.backends.github.GitHubSkillSource)(\*[, token, http_get])   | SkillSource backed by the GitHub API.   |
|---------------------------------------------------------------------------------------------|-----------------------------------------|

### *class* skill.backends.github.GitHubSkillSource(`*`, token=None, http_get=None)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

SkillSource backed by the GitHub API.

Searches for SKILL.md files via the Code Search API and fetches
skill content via the Contents API.

```pycon
>>> src = GitHubSkillSource()
>>> src.name
'github'
>>> isinstance(src, GitHubSkillSource)
True
```

#### list_repo_skills(owner, repo)

List all skills in a GitHub repo using the Trees API.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`SkillInfo`](_autosummary/skill.base.html.md#skill.base.SkillInfo)]

#### search(query, `*`, max_results=10)

Search GitHub for SKILL.md files matching query.

Uses the Code Search API: `filename:SKILL.md {query}`.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`SkillInfo`](_autosummary/skill.base.html.md#skill.base.SkillInfo)]


# _autosummary/skill.backends.skillsdirectory.html.md

# skill.backends.skillsdirectory

SkillsDirectory backend for skill discovery and fetching.

### Classes

| [`SkillsDirectorySource`](_autosummary/skill.backends.skillsdirectory.html.md#skill.backends.skillsdirectory.SkillsDirectorySource)(\*[, token, http_get])   | SkillSource backed by skillsdirectory.com.   |
|-------------------------------------------------------------------------------------------------|----------------------------------------------|

### *class* skill.backends.skillsdirectory.SkillsDirectorySource(`*`, token=None, http_get=None)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

SkillSource backed by skillsdirectory.com.

Requires a `SKILLSDIRECTORY_API_KEY` environment variable or explicit *token*.
Free tier: 100 requests/day.

```pycon
>>> src = SkillsDirectorySource(token="my-key")
>>> src.name
'skillsdirectory'
```

#### search(query, `*`, max_results=10)

Search SkillsDirectory for skills matching *query*.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`SkillInfo`](_autosummary/skill.base.html.md#skill.base.SkillInfo)]


# _autosummary/skill.backends.smithery.html.md

# skill.backends.smithery

Smithery backend for skill discovery and fetching.

### Classes

| [`SmitherySkillSource`](_autosummary/skill.backends.smithery.html.md#skill.backends.smithery.SmitherySkillSource)(\*[, token, http_get])   | SkillSource backed by the Smithery API.   |
|-----------------------------------------------------------------------------------------------|-------------------------------------------|

### *class* skill.backends.smithery.SmitherySkillSource(`*`, token=None, http_get=None)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

SkillSource backed by the Smithery API.

Searches the `/skills` endpoint for agent skills.  No authentication
is required for read operations.

```pycon
>>> src = SmitherySkillSource()
>>> src.name
'smithery'
```

#### search(query, `*`, max_results=10)

Search Smithery for skills matching *query*.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`SkillInfo`](_autosummary/skill.base.html.md#skill.base.SkillInfo)]


# _autosummary/skill.base.html.md

# skill.base

Core data model and SKILL.md parsing.

### Module Attributes

| [`KNOWN_FRONTMATTER_KEYS`](_autosummary/skill.base.html.md#skill.base.KNOWN_FRONTMATTER_KEYS)   | Top-level frontmatter keys `SkillMeta` models as named fields.   |
|---------------------------------------------------------------------------|------------------------------------------------------------------|

### Functions

| [`discover_resources`](_autosummary/skill.base.html.md#skill.base.discover_resources)(path)    | Scan a skill directory for bundled resource subdirectories.                             |
|------------------------------------------------------------------------------|-----------------------------------------------------------------------------------------|
| [`parse_frontmatter`](_autosummary/skill.base.html.md#skill.base.parse_frontmatter)(content)  | Parse YAML frontmatter delimited by `---` from markdown content.                        |
| [`parse_skill_md`](_autosummary/skill.base.html.md#skill.base.parse_skill_md)(content)     | Parse a SKILL.md string into (SkillMeta, body).                                         |
| [`render_frontmatter`](_autosummary/skill.base.html.md#skill.base.render_frontmatter)(meta)    | Render a dict as YAML frontmatter block.                                                |
| [`render_skill_md`](_autosummary/skill.base.html.md#skill.base.render_skill_md)(meta, body) | Render a SKILL.md string from meta and body.                                            |
| [`split_frontmatter`](_autosummary/skill.base.html.md#skill.base.split_frontmatter)(content)  | `(yaml_text, body)` of markdown that opens with a `---` frontmatter block, else `None`. |

### Classes

| [`Skill`](_autosummary/skill.base.html.md#skill.base.Skill)(meta, body[, resources, source_path])      | A fully parsed skill: frontmatter + body + resource manifest.   |
|---------------------------------------------------------------------------------------------------|-----------------------------------------------------------------|
| [`SkillInfo`](_autosummary/skill.base.html.md#skill.base.SkillInfo)(canonical_key, name, description, ...) | Lightweight metadata for search results (no body).              |
| [`SkillMeta`](_autosummary/skill.base.html.md#skill.base.SkillMeta)(name, description[, audience, ...])    | Parsed YAML frontmatter from a SKILL.md file.                   |

### skill.base.KNOWN_FRONTMATTER_KEYS *= frozenset({'allowed-tools', 'audience', 'compatibility', 'description', 'license', 'metadata', 'name'})*

Top-level frontmatter keys `SkillMeta` models as named fields. Anything else
is an unknown/namespaced key (e.g. another tool’s `coact:` block) and is kept
verbatim in [`SkillMeta.extra`](_autosummary/skill.base.html.md#skill.base.SkillMeta.extra) so it survives a parse→render round-trip.

### *class* skill.base.Skill(meta, body, resources=dict(), source_path=None)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

A fully parsed skill: frontmatter + body + resource manifest.

```pycon
>>> s = Skill(meta=SkillMeta(name='test', description='A test'), body='# Hello')
>>> s.meta.name
'test'
```

#### *classmethod* from_path(path)

Load a Skill from a directory containing SKILL.md.

`path` should be the skill directory (containing SKILL.md).

* **Return type:**
  [`Skill`](_autosummary/skill.base.html.md#skill.base.Skill)

#### *classmethod* from_string(content)

Parse a Skill from a SKILL.md string (no resource discovery).

```pycon
>>> s = Skill.from_string("---\nname: x\ndescription: y\n---\nbody")
>>> s.meta.name
'x'
```

* **Return type:**
  [`Skill`](_autosummary/skill.base.html.md#skill.base.Skill)

#### to_string()

Render this skill as a SKILL.md string.

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

#### write_to(path)

Write this skill to a directory, creating SKILL.md and resource dirs.

* **Return type:**
  [`None`](https://docs.python.org/3/builtins/constants.html#None)

### *class* skill.base.SkillInfo(canonical_key, name, description, source, url=None, owner=None, installed=False)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

Lightweight metadata for search results (no body).

```pycon
>>> si = SkillInfo(canonical_key='owner/test', name='test', description='A test', source='local')
>>> si.canonical_key
'owner/test'
```

#### *property* on_github *: [tuple](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[str](https://docs.python.org/3/builtins/stdtypes.html#str), [str](https://docs.python.org/3/builtins/stdtypes.html#str)] | [None](https://docs.python.org/3/builtins/constants.html#None)*

`(owner/repo, path of the SKILL.md)` of a skill whose `url` leads to its
folder or file on GitHub: the arguments of `skill.install_from_github()`. None
for any other url: elsewhere, a repository without saying which skill of it, a
skill that is the whole repository (which `gh skill` does not install), a branch
other than `main`, `master` or `HEAD`, or a name with unusual characters.

```pycon
>>> url = 'https://github.com/anthropics/skills/tree/main/skills/pdf'
>>> SkillInfo('anthropics/skills/pdf', 'PDF', '', 'awesome-list', url=url).on_github
('anthropics/skills', 'skills/pdf/SKILL.md')
>>> SkillInfo('a/x', 'x', '', 'composio', url='https://composio.dev/x').on_github
```

### *class* skill.base.SkillMeta(name, description, audience=None, license=None, compatibility=None, metadata=dict(), allowed_tools=list(), extra=dict())

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

Parsed YAML frontmatter from a SKILL.md file.

```pycon
>>> m = SkillMeta(name='test', description='A test skill')
>>> m.name
'test'
```

Unknown/namespaced top-level keys are preserved in [`extra`](_autosummary/skill.base.html.md#skill.base.SkillMeta.extra) and re-emitted
on render, so a tool’s additive frontmatter block isn’t silently dropped:

```pycon
>>> m = SkillMeta(name='t', description='d', extra={'coact': {'model': 'sonnet'}})
>>> m.to_dict()['coact']
{'model': 'sonnet'}
```

#### extra *: [dict](https://docs.python.org/3/builtins/stdtypes.html#dict)[[str](https://docs.python.org/3/builtins/stdtypes.html#str), [Any](https://docs.python.org/3/library/typing.html#typing.Any)]*

Unknown/namespaced top-level frontmatter keys, kept verbatim for round-trip.

#### to_dict()

Convert to a dict suitable for YAML frontmatter, omitting None values.

Named fields render first (stable order); preserved [`extra`](_autosummary/skill.base.html.md#skill.base.SkillMeta.extra) keys
follow, so namespaced blocks survive `parse_skill_md` → `render_skill_md`.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### skill.base.discover_resources(path)

Scan a skill directory for bundled resource subdirectories.

```pycon
>>> import tempfile
>>> with tempfile.TemporaryDirectory() as d:
...     p = Path(d)
...     (p / 'scripts').mkdir()
...     (p / 'scripts' / 'run.py').touch()
...     r = discover_resources(p)
...     r['scripts']
['run.py']
```

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]]

### skill.base.parse_frontmatter(content)

Parse YAML frontmatter delimited by `---` from markdown content.

```pycon
>>> meta, body = parse_frontmatter("---\nname: test\ndescription: A test\n---\n# Hello")
>>> meta['name']
'test'
>>> body.strip()
'# Hello'
>>> parse_frontmatter("no frontmatter here")
({}, 'no frontmatter here')
```

Raises `yaml.YAMLError`, and nothing else, for frontmatter that is not a YAML mapping.

* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict), [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]

### skill.base.parse_skill_md(content)

Parse a SKILL.md string into (SkillMeta, body).

```pycon
>>> meta, body = parse_skill_md("---\nname: foo\ndescription: bar\n---\nHello")
>>> meta.name
'foo'
>>> body
'Hello'
```

* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`SkillMeta`](_autosummary/skill.base.html.md#skill.base.SkillMeta), [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]

### skill.base.render_frontmatter(meta)

Render a dict as YAML frontmatter block.

```pycon
>>> print(render_frontmatter({'name': 'test', 'description': 'A test'}))
---
name: test
description: A test
---
```

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### skill.base.render_skill_md(meta, body)

Render a SKILL.md string from meta and body.

```pycon
>>> s = render_skill_md(SkillMeta(name='x', description='y'), 'Hello')
>>> 'name: x' in s and 'Hello' in s
True
```

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### skill.base.split_frontmatter(content)

`(yaml_text, body)` of markdown that opens with a `---` frontmatter block,
else `None`. The closing `---` must be a line of its own, so a value holding
`---` does not end the block (addaix/skill#35).

```pycon
>>> split_frontmatter("---\ndescription: a --- b\nname: x\n---\nbody")
('description: a --- b\nname: x\n', 'body')
>>> split_frontmatter("no frontmatter") is None
True
```

* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)] | [`None`](https://docs.python.org/3/builtins/constants.html#None)


# _autosummary/skill.bundled.html.md

# skill.bundled

Link a package’s bundled skills and agents into one or more Claude homes.

Packages that ship `<pkg>/data/skills/<name>/` (and `<pkg>/data/agents/<name>.md`)
all need the same ~25 lines: link each into `~/.claude/skills` (or several Claude
homes, e.g. a second account’s `CLAUDE_CONFIG_DIR`), idempotently, reporting `ok` /
`install` / `conflict` per asset and never overwriting something that is not ours
without `force`. This is that mechanism, once.

**Pure standard library and self-contained on purpose**: a package that keeps zero
runtime dependencies can copy this file instead of depending on `skill`.

```pycon
>>> import tempfile, pathlib
>>> root = pathlib.Path(tempfile.mkdtemp())
>>> (root / "data/skills/demo").mkdir(parents=True)
>>> _ = (root / "data/skills/demo/SKILL.md").write_text("---\nname: demo\n---\n")
>>> home = root / "home"
>>> [r["action"] for r in install_bundled(root / "data", homes=[home])]
['install']
>>> [r["action"] for r in install_bundled(root / "data", homes=[home])]
['ok']
```

[`uninstall_bundled()`](_autosummary/skill.bundled.html.md#skill.bundled.uninstall_bundled) is the way back:

```pycon
>>> [r["action"] for r in uninstall_bundled(root / "data", homes=[home])]
['remove']
```

### Functions

| [`claude_homes`](_autosummary/skill.bundled.html.md#skill.bundled.claude_homes)()                                  | Every Claude Code home on this machine: `~/.claude` and `~/.claude-*`.                                                                                                 |
|--------------------------------------------------------------------------------------------------|------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| [`install_bundled`](_autosummary/skill.bundled.html.md#skill.bundled.install_bundled)(source_dir, \*[, homes, ...])   | Install a package's bundled skills and agents into each Claude home.                                                                                                   |
| [`install_counts`](_autosummary/skill.bundled.html.md#skill.bundled.install_counts)(rows)                            | Totals of [`install_bundled()`](_autosummary/skill.bundled.html.md#skill.bundled.install_bundled) rows by action, always with these three keys (and `error` or `orphan` when there is one). |
| [`uninstall_bundled`](_autosummary/skill.bundled.html.md#skill.bundled.uninstall_bundled)(source_dir, \*[, homes, ...]) | Remove from each Claude home what [`install_bundled()`](_autosummary/skill.bundled.html.md#skill.bundled.install_bundled) placed for a package.                                             |

### skill.bundled.claude_homes()

Every Claude Code home on this machine: `~/.claude` and `~/.claude-*`.

`~/.claude` counts whenever it exists (a fresh home has no `skills` folder yet,
addaix/skill#37); another `~/.claude-*` folder counts when it has a `skills`
folder. `CLAUDE_CONFIG_DIR`, when set, is included even if it has none yet.

```pycon
>>> all(isinstance(h, Path) for h in claude_homes())
True
```

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`Path`](https://docs.python.org/3/library/pathlib.html#pathlib.Path)]

### skill.bundled.install_bundled(source_dir, `*`, homes=None, force=False, dry_run=False, only=None, copy=False, orphans=False)

Install a package’s bundled skills and agents into each Claude home.

`source_dir` holds `skills/<name>/` directories and/or `agents/<name>.md` files
(a package’s `data` folder). `homes` defaults to [`claude_homes()`](_autosummary/skill.bundled.html.md#skill.bundled.claude_homes). `only`
names the assets to install (default: all); an unknown name raises `ValueError`.
`copy` places copies instead of links (a link is the default, so upgrading the
package upgrades the skill; a copy is also what happens where symlinks fail, and when
the package runs from a throwaway install, such as `uvx`, whose files go away).
A copy placed here is replaced when the package’s skill changed, without `force`,
as long as nobody edited it. `orphans` adds a row for each asset placed here that the
package no longer ships (dropped or renamed), whatever `only` says;
[`uninstall_bundled()`](_autosummary/skill.bundled.html.md#skill.bundled.uninstall_bundled) removes them, except those edited since.
Returns one row per (home, asset) with these keys:

- `home`, `name`: where and which asset;
- `kind`: `"skill"` or `"agent"`;
- `source`: the path the asset is installed from;
- `destination`: the path it is (or would be) installed to;
- `found`: what was at `destination` before: `""` (nothing), `"link"` (a
  symlink, to the source or elsewhere), `"copy"` (a faithful copy of the source)
  or `"other"` (different content), so a caller can say *which* conflict it is;
- `action`: one of
  - `"ok"`: already installed (a link to the source, or an identical copy; where a
    copy is to be placed, a link is replaced by one);
  - `"install"`: installed now (or would be, under `dry_run`);
  - `"conflict"`: something else is at that name; left alone unless `force`.
    A dangling link at that name (its target gone) is not a conflict: it is replaced.
    Also what `force` does not change: a folder that holds the package itself, and
    a home whose `skills` or `agents` is a link into a Python package’s own data
    folder, or into another git checkout where a real file or folder has that name;
  - `"orphan"`: only with `orphans`: placed for an asset that is no longer there;
    `reason` is `no longer shipped`, or why [`uninstall_bundled()`](_autosummary/skill.bundled.html.md#skill.bundled.uninstall_bundled) leaves it;
  - `"error"`: it could not be looked at or placed; `reason` says why, a warning
    is given, and the other assets go on.
- `method`: `"symlink"` or `"copy"`; empty when nothing was placed (`ok`,
  `conflict`, `dry_run`);
- `reason`: a short phrase: `not present`, `already linked`, `replacing`
  (something was there and is replaced), `identical copy`, `something else there`,
  `edited since it was installed`, or a sentence for the rarer cases above.

`source_dir` may be relative: it is resolved first, so links point at the real
source whatever the current directory is later.

```pycon
>>> install_bundled("/no/such/folder", homes=["/tmp/never-used"])
[]
```

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)]

### skill.bundled.install_counts(rows)

Totals of [`install_bundled()`](_autosummary/skill.bundled.html.md#skill.bundled.install_bundled) rows by action, always with these three keys
(and `error` or `orphan` when there is one).

```pycon
>>> install_counts([{"action": "ok"}, {"action": "install"}, {"action": "ok"}])
{'install': 1, 'ok': 2, 'conflict': 0}
```

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`int`](https://docs.python.org/3/builtins/functions.html#int)]

### skill.bundled.uninstall_bundled(source_dir, `*`, homes=None, package=None, orphans=False, dry_run=False)

Remove from each Claude home what [`install_bundled()`](_autosummary/skill.bundled.html.md#skill.bundled.install_bundled) placed for a package.

That is: a link to an asset of `source_dir`, dangling ones included (also those that
lead to where the package was installed before), and a copy with the package’s marker
that nobody edited. Everything else stays: an edited copy, a folder without a marker, a
link through another link, what another package placed, and a copy whose marker does
not tell that it is of `source_dir`: it names another folder of the package, or it is
of a source that is in no package, or an earlier version of this installer made it for
an asset that is no longer there. `orphans` removes only what was placed for an asset that the package no longer
ships (dropped or renamed); it raises `ValueError` for a `source_dir` without a
`skills` or `agents` folder.

Without `orphans`, `source_dir` need not exist any more. The copies are then known
by `package`, the name of the import package (not of the distribution); by default it
is the one that holds `source_dir`, and naming another one raises `ValueError`.

Returns rows with the keys of [`install_bundled()`](_autosummary/skill.bundled.html.md#skill.bundled.install_bundled), for what was placed here and
for whatever else has the name of a bundled asset. `action` is `"remove"` (removed
now, or would be under `dry_run`), `"conflict"` (left alone; `reason` says why)
or `"error"`; `method` says what was removed, `"symlink"` or `"copy"`.

```pycon
>>> uninstall_bundled("/no/such/folder", homes=["/tmp/never-used"])
[]
```

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)]


# _autosummary/skill.cli_format.html.md

# skill.cli_format

Terminal-friendly formatting for CLI output.

### Functions

| [`format_path_dict`](_autosummary/skill.cli_format.html.md#skill.cli_format.format_path_dict)(d, \*[, verb])              | Format a {name: path} dict as readable output.            |
|-----------------------------------------------------------------------------------------------|-----------------------------------------------------------|
| [`format_skill`](_autosummary/skill.cli_format.html.md#skill.cli_format.format_skill)(skill, \*[, url, dep_warnings]) | Format a full Skill for terminal display.                 |
| [`format_skill_info`](_autosummary/skill.cli_format.html.md#skill.cli_format.format_skill_info)(info)                      | Format a single SkillInfo as a compact one-liner.         |
| [`format_skill_info_table`](_autosummary/skill.cli_format.html.md#skill.cli_format.format_skill_info_table)(items)               | Format a list of SkillInfo as an aligned, readable table. |
| [`format_sources`](_autosummary/skill.cli_format.html.md#skill.cli_format.format_sources)(sources)                      | Format a list of source dicts for terminal display.       |

### skill.cli_format.format_path_dict(d, `*`, verb='Installed')

Format a {name: path} dict as readable output.

```pycon
>>> from pathlib import Path
>>> out = format_path_dict({'claude-code': Path('/a/b')}, verb='Installed')
>>> 'claude-code' in out
True
```

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### skill.cli_format.format_skill(skill, `*`, url=None, dep_warnings=None)

Format a full Skill for terminal display.

```pycon
>>> from skill.base import SkillMeta
>>> s = Skill(meta=SkillMeta(name='test', description='A test'), body='# Hello')
>>> 'Name:' in format_skill(s)
True
>>> 'WARNING' in format_skill(s, dep_warnings=['Missing dependencies: alice/foo'])
True
```

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### skill.cli_format.format_skill_info(info)

Format a single SkillInfo as a compact one-liner.

```pycon
>>> si = SkillInfo('owner/test', 'test', 'A test skill', 'local', installed=True)
>>> '✓' in format_skill_info(si)
True
```

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### skill.cli_format.format_skill_info_table(items)

Format a list of SkillInfo as an aligned, readable table.

Shows URL on a second line when available, and below it the command that installs a
skill found on GitHub.

```pycon
>>> items = [
...     SkillInfo('alice/lint', 'lint', 'Lint Python code', 'local', installed=True),
...     SkillInfo('bob/react-tips', 'react-tips', 'React best practices guide', 'github',
...               url='https://github.com/bob/tips/blob/HEAD/react-tips/SKILL.md'),
... ]
>>> out = format_skill_info_table(items)
>>> '✓' in out and 'alice/lint' in out
True
>>> 'https://github.com/bob/tips' in out
True
>>> 'skill gh-install bob/tips react-tips/SKILL.md' in out
True
```

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### skill.cli_format.format_sources(sources)

Format a list of source dicts for terminal display.

```pycon
>>> out = format_sources([{'name': 'github', 'homepage': 'https://github.com', 'enabled': True}])
>>> 'github' in out and 'https://github.com' in out
True
```

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)


# _autosummary/skill.completion.html.md

# skill.completion

Shell completion setup and diagnostics.

### Functions

| [`install_completion`](_autosummary/skill.completion.html.md#skill.completion.install_completion)()       | Register shell completion for `skill` in the user's shell config.   |
|-----------------------------------------------------------------------------|---------------------------------------------------------------------|
| [`is_completion_registered`](_autosummary/skill.completion.html.md#skill.completion.is_completion_registered)() | Check whether shell completion for `skill` appears to be set up.    |
| [`maybe_hint_completion`](_autosummary/skill.completion.html.md#skill.completion.maybe_hint_completion)()    | Print a one-time hint about shell completion if it isn't set up.    |

### skill.completion.install_completion()

Register shell completion for `skill` in the user’s shell config.

Returns a status message describing what was done.

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### skill.completion.is_completion_registered()

Check whether shell completion for `skill` appears to be set up.

Looks for the `register-python-argcomplete skill` line in the
user’s shell config, or checks if argcomplete global activation is present.

* **Return type:**
  [`bool`](https://docs.python.org/3/builtins/functions.html#bool)

### skill.completion.maybe_hint_completion()

Print a one-time hint about shell completion if it isn’t set up.

Called on first CLI invocation. Writes a marker file so the hint
is only shown once.

* **Return type:**
  [`None`](https://docs.python.org/3/builtins/constants.html#None)


# _autosummary/skill.config.html.md

# skill.config

Configuration management via platformdirs and TOML.

### Functions

| [`cache_dir`](_autosummary/skill.config.html.md#skill.config.cache_dir)()                     | Return the platform-specific cache directory for skill.             |
|----------------------------------------------------------------------------------|---------------------------------------------------------------------|
| [`config_dir`](_autosummary/skill.config.html.md#skill.config.config_dir)()                    | Return the platform-specific config directory for skill.            |
| [`config_path`](_autosummary/skill.config.html.md#skill.config.config_path)()                   | Return the path to the config TOML file.                            |
| [`data_dir`](_autosummary/skill.config.html.md#skill.config.data_dir)()                      | Return the platform-specific data directory for skill.              |
| [`load_config`](_autosummary/skill.config.html.md#skill.config.load_config)([path])             | Load config from TOML, falling back to defaults for missing fields. |
| [`save_config`](_autosummary/skill.config.html.md#skill.config.save_config)(config, \*[, path]) | Save config to TOML.                                                |
| [`skills_dir`](_autosummary/skill.config.html.md#skill.config.skills_dir)()                    | Return the canonical skills storage directory.                      |

### Classes

| [`SkillConfig`](_autosummary/skill.config.html.md#skill.config.SkillConfig)([default_agent_targets, ...])   | Root configuration schema with sensible defaults for zero-config first run.   |
|----------------------------------------------------------------------------------------------|-------------------------------------------------------------------------------|

### *class* skill.config.SkillConfig(default_agent_targets=<factory>, default_scope='project', install_method='symlink', ai_provider_model='anthropic:claude-sonnet-4-20250514', github_enabled=True, smithery_enabled=True, composio_enabled=True, awesome_list_enabled=True, skillsdirectory_enabled=True)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

Root configuration schema with sensible defaults for zero-config first run.

```pycon
>>> c = SkillConfig()
>>> c.default_agent_targets
['claude-code']
>>> c.install_method
'symlink'
```

`default_agent_targets`, `default_scope` (`"project"` or `"global"`) and
`install_method` (`"symlink"` or `"copy"`) are what `install`,
`install_from_package` and `uninstall` do when they are not told; `link_skills`
follows `install_method` only. There is no setting for an API key: the AI providers
take theirs from the environment.

### skill.config.cache_dir()

Return the platform-specific cache directory for skill.

```pycon
>>> isinstance(cache_dir(), Path)
True
```

* **Return type:**
  [`Path`](https://docs.python.org/3/library/pathlib.html#pathlib.Path)

### skill.config.config_dir()

Return the platform-specific config directory for skill.

```pycon
>>> isinstance(config_dir(), Path)
True
```

* **Return type:**
  [`Path`](https://docs.python.org/3/library/pathlib.html#pathlib.Path)

### skill.config.config_path()

Return the path to the config TOML file.

```pycon
>>> config_path().name
'config.toml'
```

* **Return type:**
  [`Path`](https://docs.python.org/3/library/pathlib.html#pathlib.Path)

### skill.config.data_dir()

Return the platform-specific data directory for skill.

```pycon
>>> isinstance(data_dir(), Path)
True
```

* **Return type:**
  [`Path`](https://docs.python.org/3/library/pathlib.html#pathlib.Path)

### skill.config.load_config(path=None)

Load config from TOML, falling back to defaults for missing fields. A setting that
was dropped is told in a warning (by name, never its value) and otherwise ignored.

```pycon
>>> c = load_config(Path('/nonexistent/config.toml'))
>>> c.default_scope
'project'
```

* **Return type:**
  [`SkillConfig`](_autosummary/skill.config.html.md#skill.config.SkillConfig)

### skill.config.save_config(config, `*`, path=None)

Save config to TOML.

```pycon
>>> import tempfile
>>> with tempfile.TemporaryDirectory() as d:
...     p = Path(d) / 'config.toml'
...     save_config(SkillConfig(), path=p)
...     p.exists()
True
```

* **Return type:**
  [`None`](https://docs.python.org/3/builtins/constants.html#None)

### skill.config.skills_dir()

Return the canonical skills storage directory.

```pycon
>>> skills_dir().name
'skills'
```

* **Return type:**
  [`Path`](https://docs.python.org/3/library/pathlib.html#pathlib.Path)


# _autosummary/skill.create.html.md

# skill.create

### skill.create(name, `*`, description='', body='', owner='_local', store=None)

Create a new skill and store it locally; `FileExistsError` if the store has it.

```pycon
>>> import tempfile
>>> from pathlib import Path
>>> store = LocalSkillStore(root=Path(tempfile.mkdtemp()))
>>> s = create('my-skill', description='Does things', store=store)
>>> s.meta.name
'my-skill'
>>> '_local/my-skill' in store
True
>>> create('my-skill', store=store)
Traceback (most recent call last):
...
FileExistsError: _local/my-skill exists already; `skill show _local/my-skill` prints its folder: edit its SKILL.md there, or move the folder away
```

* **Return type:**
  [`Skill`](_autosummary/skill.base.html.md#skill.base.Skill)


# _autosummary/skill.install.html.md

# skill.install

### skill.install(key, `*`, agent_targets=None, scope=None, copy=None, force=False, project_dir=None, store=None)

Install a skill into one or more agent target directories.

Returns a dict mapping agent target names to the paths where the skill
was installed.

* **Parameters:**
  * **key** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str)) – Canonical skill key (e.g., `'owner/skill-name'`).
  * **agent_targets** ([`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)] | [`None`](https://docs.python.org/3/builtins/constants.html#None)) – Agent targets to install into. Defaults to config’s `default_agent_targets`.
  * **scope** ([`str`](https://docs.python.org/3/builtins/stdtypes.html#str) | [`None`](https://docs.python.org/3/builtins/constants.html#None)) – `'project'` or `'global'`. Defaults to `'project'` when `project_dir` is
    given, else to config’s `default_scope`.
  * **copy** ([`bool`](https://docs.python.org/3/builtins/functions.html#bool) | [`None`](https://docs.python.org/3/builtins/constants.html#None)) – Copy (True) or symlink (False). Defaults to config’s `install_method`.
  * **force** ([`bool`](https://docs.python.org/3/builtins/functions.html#bool)) – If True, overwrite existing files/links. Without it, whatever this package did
    not install for the same skill, or was edited since, raises `FileExistsError`,
    rules files and a skill’s section of a shared one (`copilot-instructions`,
    `gemini-md`) included. So does, once the skill has changed, a file that a
    registered translator writes in another format than Markdown. Not even with it is
    a section replaced whose first or last line is missing (`FileExistsError`).
  * **project_dir** ([`Path`](https://docs.python.org/3/library/pathlib.html#pathlib.Path) | [`str`](https://docs.python.org/3/builtins/stdtypes.html#str) | [`None`](https://docs.python.org/3/builtins/constants.html#None)) – Project root. Auto-detected if None.
  * **store** ([`LocalSkillStore`](_autosummary/skill.stores.html.md#skill.stores.LocalSkillStore) | [`None`](https://docs.python.org/3/builtins/constants.html#None)) – Skill store to read from. Uses default if None.
* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`Path`](https://docs.python.org/3/library/pathlib.html#pathlib.Path)]


# _autosummary/skill.layer.html.md

# skill.layer

Layer a specialisation over a core skill: core + keyed overlay -> one rendered SKILL.md.

A **core** skill is generic (no client, no project). A **specialisation** adapts it for one
client or domain without copying it. The specialisation’s source is a small
`overlay.yaml` in its own skill folder; [`render_skill()`](_autosummary/skill.layer.html.md#skill.layer.render_skill) writes that folder’s
`SKILL.md` from the core’s current text plus the overlay, and copies the core’s
`references/`, `scripts/` and `assets/` beside it so the folder travels alone. Re-render
and every improvement to the core flows in; nothing is merged by hand.

The model reading the rendered skill sees **one document with no contradictions**: values
are substituted, overridden rules are replaced in place, removed rules are gone. That is the
point of rendering instead of loading two skills side by side, where the model would have
to decide which of two conflicting lines wins (and does so unreliably).

What a core declares, so a layer can address it by key instead of by line:

- an `## Extension points` table: `| `key` | default | meaning |`; a layer sets values
  with `set: {key: value}`;
- rule IDs: a rule is a line (list item or paragraph) starting `**TR-3**`; a layer
  overrides or removes it with `rule: TR-3`. A `{heading, quote}` anchor reaches any
  other passage, as an escape hatch the lint counts.

`overlay.yaml`:

```default
name: acme-temporal-reasoning
description: Temporal reasoning for Acme trips (Acme's date conventions) ...
core: temporal-reasoning        # a skill name (looked up) or a path
set:
  date-order: DMY
items:
  - id: ACME-TR-1
    kind: add                   # add | override | remove
    text: "A fiscal week starts on Saturday."
    reason: "Acme's reports count weeks from Saturday."
    origin: "issue 12"
    class: instance             # instance (this client) | mechanic (useful to all)
    forwarded: not-needed       # no | not-needed | <url of the core issue>
  - id: ACME-TR-2
    kind: override
    rule: TR-4
    text: "**TR-4** Acme writes dates day first: 03/04 is 3 April."
    reason: ...
```

Items carry Debian DEP-3’s provenance fields (`origin`, `forwarded`) so that a rule
useful to every client (`class: mechanic`) is noticed and sent upstream to the core
instead of living on as a local patch: [`check()`](_autosummary/skill.layer.html.md#skill.layer.check) lists them.

```pycon
>>> core = '''# Temporal reasoning
...
... ## Extension points
...
... | key | default | meaning |
... |---|---|---|
... | `date-order` | ask | how to read 03/04 |
...
... ## Rules
...
... - **TR-1** Trips are half-open intervals.
... - **TR-2** Never guess a year silently.
... '''
>>> overlay = {"name": "acme-tr", "description": "Acme", "core": "x",
...   "set": {"date-order": "DMY"},
...   "items": [{"id": "ACME-1", "kind": "override", "rule": "TR-2",
...              "text": "**TR-2** Acme trips are always next year.", "reason": "r"},
...             {"id": "ACME-2", "kind": "add", "text": "Weeks start on Saturday.",
...              "reason": "r"}]}
>>> body = apply_overlay(core, overlay)
>>> "DMY" in body, "guess a year" in body, "always next year" in body, "**ACME-2**" in body
(True, False, True, True)
>>> lint(overlay | {"set": {"week-start": "Mo"}}, core)[0]["code"]
'unknown-extension-point'
```

### Module Attributes

| [`RESOURCE_DIRS`](_autosummary/skill.layer.html.md#skill.layer.RESOURCE_DIRS)   | The folders of a core copied beside the rendered SKILL.md.   |
|------------------------------------------------------------------|--------------------------------------------------------------|
| [`MARKER`](_autosummary/skill.layer.html.md#skill.layer.MARKER)          | The name in this host's GENERATED line.                      |

### Functions

| [`apply_overlay`](_autosummary/skill.layer.html.md#skill.layer.apply_overlay)(core_body, overlay)               | The core body with the overlay's values set and its items applied ([`skill.overlay.apply()`](_autosummary/skill.overlay.html.md#skill.overlay.apply)).   |
|--------------------------------------------------------------------------------------------------|-------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| [`check`](_autosummary/skill.layer.html.md#skill.layer.check)(skill_dir, \*[, search_dirs])             | Is the rendered skill current? `{status, reasons, findings, upstream}`.                                                                                           |
| [`core_fingerprint`](_autosummary/skill.layer.html.md#skill.layer.core_fingerprint)(core_dir)                      | A short hash of the core's SKILL.md and resources: changes when the core changes.                                                                                 |
| [`default_core_dirs`](_autosummary/skill.layer.html.md#skill.layer.default_core_dirs)([project])                    | Where a core named by bare name is looked up, in order.                                                                                                           |
| [`file_status`](_autosummary/skill.layer.html.md#skill.layer.file_status)(path)                               | `missing`, `generated` (hash matches), `hand-edited` or `foreign` (no stamp).                                                                                     |
| [`find_core`](_autosummary/skill.layer.html.md#skill.layer.find_core)(ref, \*[, search_dirs, relative_to])  | The folder of the core skill `ref`: a path, or a name looked up in search dirs.                                                                                   |
| [`lint`](_autosummary/skill.layer.html.md#skill.layer.lint)(overlay, core_body)                        | Problems of an overlay against its core: each `{level, code, item, message}`.                                                                                     |
| [`load_overlay`](_autosummary/skill.layer.html.md#skill.layer.load_overlay)(path)                              | The overlay mapping from `overlay.yaml` (or a skill folder holding one).                                                                                          |
| [`render`](_autosummary/skill.layer.html.md#skill.layer.render)(overlay, core_dir)                       | The rendered `SKILL.md` text (stamped) for `overlay` over the core in `core_dir`.                                                                                 |
| [`render_skill`](_autosummary/skill.layer.html.md#skill.layer.render_skill)(skill_dir, \*[, search_dirs, ...]) | Render `skill_dir/SKILL.md` from its `overlay.yaml` and the core.                                                                                                 |

### skill.layer.MARKER *= 'skill layer'*

The name in this host’s GENERATED line.

### skill.layer.RESOURCE_DIRS *= ('references', 'scripts', 'assets')*

The folders of a core copied beside the rendered SKILL.md.

### skill.layer.apply_overlay(core_body, overlay)

The core body with the overlay’s values set and its items applied
([`skill.overlay.apply()`](_autosummary/skill.overlay.html.md#skill.overlay.apply)).

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### skill.layer.check(skill_dir, `*`, search_dirs=None)

Is the rendered skill current? `{status, reasons, findings, upstream}`.

`status` is `current`, `stale` (the core or the overlay changed since the render:
run `skill layer-render`), `hand-edited`, `unrendered` or `broken` (the lint
has errors: a target vanished from the core, an unknown key). `upstream` lists the
items marked `class: mechanic` that were not forwarded to the core.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### skill.layer.core_fingerprint(core_dir)

A short hash of the core’s SKILL.md and resources: changes when the core changes.

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### skill.layer.default_core_dirs(project='.')

Where a core named by bare name is looked up, in order.

The project’s own skill folders (`.claude/skills`, `.agents/skills`), then every
Claude Code home’s `skills` (`claude_homes()`: `~/.claude`, `~/.claude-*`,
`CLAUDE_CONFIG_DIR`), then `~/.agents/skills`.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`Path`](https://docs.python.org/3/library/pathlib.html#pathlib.Path)]

### skill.layer.file_status(path)

`missing`, `generated` (hash matches), `hand-edited` or `foreign` (no stamp).

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### skill.layer.find_core(ref, `*`, search_dirs=None, relative_to=None)

The folder of the core skill `ref`: a path, or a name looked up in search dirs.

Search order for a name: `search_dirs`, by default [`default_core_dirs()`](_autosummary/skill.layer.html.md#skill.layer.default_core_dirs).

* **Return type:**
  [`Path`](https://docs.python.org/3/library/pathlib.html#pathlib.Path)

### skill.layer.lint(overlay, core_body)

Problems of an overlay against its core: each `{level, code, item, message}`.

`error` stops a render (an unknown key, a missing target, no reason); `warning`
does not (an anchor by quote instead of by rule ID, a mechanic not sent upstream).
The engine is [`skill.overlay.lint()`](_autosummary/skill.overlay.html.md#skill.overlay.lint). This host renders no `frontmatter:`
block (the core’s tool list is never widened), so an overlay with one is refused.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)]

### skill.layer.load_overlay(path)

The overlay mapping from `overlay.yaml` (or a skill folder holding one).

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### skill.layer.render(overlay, core_dir)

The rendered `SKILL.md` text (stamped) for `overlay` over the core in `core_dir`.

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### skill.layer.render_skill(skill_dir, `*`, search_dirs=None, force=False, write=True)

Render `skill_dir/SKILL.md` from its `overlay.yaml` and the core.

Refuses (`status: "refused"`) when the lint finds an error, or when the existing
SKILL.md was edited by hand (unless `force`). A file in the way of one of the core’s
raises `FileExistsError`; `force` replaces it, and `replaced` names it. Returns
`{status, path, findings}`.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)


# _autosummary/skill.overlay.html.md

# skill.overlay

The overlay engine: a markdown base plus a keyed overlay, applied and linted.

Host-agnostic: it knows markdown bodies, rule IDs, anchors, extension points, items
(add / override / remove), a frontmatter block and the GENERATED stamp, and nothing about
where the base or the overlay live. [`skill.layer`](_autosummary/skill.layer.html.md#module-skill.layer) is its SKILL.md host (a core skill
plus `overlay.yaml`); another host (a role-agent renderer with the same base-plus-overlay
design, say) imports these functions and passes its own parts as keyword arguments:

- `additions_heading` and `item_format`: how added items are written;
- `limits`: `max_active_items` (a budget the lint warns past) and `widening_fields`
  (frontmatter fields a change may only widen with `approved_by`), with `widens` to say
  what widening means for a field;
- `finding`: what the lint makes of each problem (the host’s own shape, codes and levels),
  or `None` for one the host does not mind;
- `verbatim` and `tidy`: whether an override goes in exactly as written, and what to do
  with the body after a removal ([`drop_empty_bullets()`](_autosummary/skill.overlay.html.md#skill.overlay.drop_empty_bullets));
- `marker` and `comment`: the name in the GENERATED line, so each host recognises its own
  files (a version after the name may change), and the comment that line is written in.

An overlay is a mapping:

```default
set: {key: value}               # values for the base's ## Extension points
items:                          # each with id, kind, reason, origin, status, class
  - {id: X-1, kind: add, text: "..."}
  - {id: X-2, kind: override, rule: TR-4, text: "**TR-4** ..."}
  - {id: X-3, kind: remove, anchor: {heading: Rules, quote: "..."}}
frontmatter:                    # per field: value, reason, origin, approved_by
  tools: {value: "Read, Bash", reason: "...", origin: "...", approved_by: "owner"}
```

```pycon
>>> base = '''## Rules
...
... - **TR-1** Trips are half-open intervals.
... - **TR-2** Never guess a year silently.
... '''
>>> overlay = {"items": [
...     {"id": "A-1", "kind": "remove", "rule": "TR-2", "reason": "r", "origin": "o"},
...     {"id": "A-2", "kind": "add", "text": "Weeks start on Saturday.", "reason": "r",
...      "origin": "o"}]}
>>> print(apply(base, overlay, additions_heading="Added"))
## Rules

- **TR-1** Trips are half-open intervals.

## Added

- **A-2** Weeks start on Saturday.

>>> lint(overlay, base)
[]
```

### Module Attributes

| [`EXTENSION_COLUMNS`](_autosummary/skill.overlay.html.md#skill.overlay.EXTENSION_COLUMNS)   | The columns of an `## Extension points` table, in order.                     |
|----------------------------------------------------------------------|------------------------------------------------------------------------------|
| [`RULE_ID`](_autosummary/skill.overlay.html.md#skill.overlay.RULE_ID)             | What a rule ID looks like where a line starts with one in bold (`**TR-3**`). |
| [`FRONTMATTER_KEYS`](_autosummary/skill.overlay.html.md#skill.overlay.FRONTMATTER_KEYS)    | The fields of one `frontmatter:` change.                                     |
| [`TOOL_LIST_FIELDS`](_autosummary/skill.overlay.html.md#skill.overlay.TOOL_LIST_FIELDS)    | they widen when they gain one.                                               |
| [`HTML_COMMENT`](_autosummary/skill.overlay.html.md#skill.overlay.HTML_COMMENT)        | in markdown, and in a YAML or TOML file.                                     |

### Functions

| [`active`](_autosummary/skill.overlay.html.md#skill.overlay.active)(overlay)                                  | The overlay's items with status `active` (the default).                                                                                                                                                                                                         |
|---------------------------------------------------------------------------------------------------|-----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| [`apply`](_autosummary/skill.overlay.html.md#skill.overlay.apply)(base_body, overlay, \*[, ...])             | The base body with the overlay's values set and its active items applied; added items go, one line each (*item_format*), under `## additions_heading` at the end (default: the overlay's `additions_heading`, else `Added by <its name>`).                      |
| [`apply_frontmatter`](_autosummary/skill.overlay.html.md#skill.overlay.apply_frontmatter)(base_meta, overlay, \*[, ...]) | *base_meta* with the overlay's `frontmatter` changes applied, except a change that widens one of `limits["widening_fields"]` without `approved_by` (the lint says so).                                                                                          |
| [`bold_id_item`](_autosummary/skill.overlay.html.md#skill.overlay.bold_id_item)(item)                               | An added item as a list line opening with its bold id (unless its text already does).                                                                                                                                                                           |
| [`convention_problems`](_autosummary/skill.overlay.html.md#skill.overlay.convention_problems)(body, \*[, heading])         | What breaks the conventions a layer addresses a core by, in a skill that is one: a skill whose `## Extension points` section holds a table.                                                                                                                     |
| [`drop_empty_bullets`](_autosummary/skill.overlay.html.md#skill.overlay.drop_empty_bullets)(body)                         | *body* without the lines that hold only a bullet or a full stop, as removing the words of a whole list item leaves them (a line inside a code fence is kept).                                                                                                   |
| [`errors`](_autosummary/skill.overlay.html.md#skill.overlay.errors)(findings)                                 | The findings that stop a render.                                                                                                                                                                                                                                |
| [`extension_points`](_autosummary/skill.overlay.html.md#skill.overlay.extension_points)(body, \*[, heading])            | The base's declared extension points: `{key: {"default", "meaning", "row"}}`.                                                                                                                                                                                   |
| [`fenced_lines`](_autosummary/skill.overlay.html.md#skill.overlay.fenced_lines)(lines)                              | The indices of *lines* inside a fenced code block, its fence lines included.                                                                                                                                                                                    |
| [`file_status`](_autosummary/skill.overlay.html.md#skill.overlay.file_status)(path, \*, marker)                    | `missing`, `generated` (digest matches), `hand-edited` or `foreign` (no stamp).                                                                                                                                                                                 |
| [`finding`](_autosummary/skill.overlay.html.md#skill.overlay.finding)(level, code, item, message)              | One problem, as [`lint()`](_autosummary/skill.overlay.html.md#skill.overlay.lint) reports it unless its host says otherwise.                                                                                                                                              |
| [`heading_level`](_autosummary/skill.overlay.html.md#skill.overlay.heading_level)(line)                              | The level of a markdown heading line, 0 for any other line.                                                                                                                                                                                                     |
| [`lint`](_autosummary/skill.overlay.html.md#skill.overlay.lint)(overlay, base_body, \*[, base_meta, ...])   | Problems of an overlay against its base: each `{level, code, item, message}`.                                                                                                                                                                                   |
| [`locate`](_autosummary/skill.overlay.html.md#skill.overlay.locate)(body, item)                               | Span an override or remove item acts on: by `rule` ID, or by `anchor` quote.                                                                                                                                                                                    |
| [`mark_pattern`](_autosummary/skill.overlay.html.md#skill.overlay.mark_pattern)(marker)                             | The GENERATED line a host with *marker* writes, as an HTML comment or a `#` one, whatever version stands after its name: a file stamped by `mytool 0.1` is still its own after an upgrade.                                                                      |
| [`rule_ids`](_autosummary/skill.overlay.html.md#skill.overlay.rule_ids)(body)                                   | Every rule ID a line of *body* opens with, in order (repeats kept), outside fenced code blocks (an example of a rule is not the rule).                                                                                                                          |
| [`rule_line`](_autosummary/skill.overlay.html.md#skill.overlay.rule_line)(rule_id, \*[, literal])                | A line that opens with the bold rule ID (a list item, a numbered item or a paragraph).                                                                                                                                                                          |
| [`rule_span`](_autosummary/skill.overlay.html.md#skill.overlay.rule_span)(body, rule_id)                         | Span of the rule whose line starts `**<rule_id>**`, through its continuation lines: the first such line that [`rule_ids()`](_autosummary/skill.overlay.html.md#skill.overlay.rule_ids) lists, so not an example in a code block.                                              |
| [`section_span`](_autosummary/skill.overlay.html.md#skill.overlay.section_span)(body, heading)                      | Character span of the section under `heading` (to the next heading of its level).                                                                                                                                                                               |
| [`set_values`](_autosummary/skill.overlay.html.md#skill.overlay.set_values)(body, values, \*[, set_by, heading])  | *body* with the extension points' values set in their table rows: each row's own line in the section, outside fenced code blocks (never an example of it), with only its second cell replaced and every other byte of the row kept, between single outer pipes. |
| `sha256_text`(text)                                                                               |                                                                                                                                                                                                                                                                 |
| [`stamp`](_autosummary/skill.overlay.html.md#skill.overlay.stamp)(content, \*, marker, source[, comment])    | *content* with the GENERATED line after its frontmatter: the digest of *content*, and *source* (what to change instead of this file), in *comment* (`HASH_COMMENT` for a YAML or TOML file; the stamp is read back in these two forms only).                    |
| [`unstamp`](_autosummary/skill.overlay.html.md#skill.overlay.unstamp)(text, \*, marker)                        | `(stored digest, text without the GENERATED line)`; `(None, text)` unstamped.                                                                                                                                                                                   |
| [`widens`](_autosummary/skill.overlay.html.md#skill.overlay.widens)(field, base_value, new_value)             | Whether changing *field* from *base_value* to *new_value* lets the result do more: a list of tools (comma-separated or a list) widens when it gains one; any other field whenever it changes.                                                                   |

### skill.overlay.EXTENSION_COLUMNS *= ('key', 'default', 'meaning')*

The columns of an `## Extension points` table, in order.

### skill.overlay.FRONTMATTER_KEYS *= ('value', 'reason', 'origin')*

The fields of one `frontmatter:` change.

### skill.overlay.HTML_COMMENT *= ('<!--', ' -->')*

in markdown, and in a YAML or TOML file.

* **Type:**
  How the GENERATED line opens and closes

### skill.overlay.RULE_ID *= '[A-Z][A-Z0-9]\*(?:-[A-Z0-9]+)\*-\\\\d+'*

What a rule ID looks like where a line starts with one in bold (`**TR-3**`).

### skill.overlay.TOOL_LIST_FIELDS *= ('tools', 'allowed-tools', 'allowed_tools')*

they widen when they gain one.

* **Type:**
  Frontmatter fields that hold a list of tools

### skill.overlay.active(overlay)

The overlay’s items with status `active` (the default).

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)]

### skill.overlay.apply(base_body, overlay, \*, additions_heading=None, item_format=<function bold_id_item>, set_by=None, extension_heading='Extension points', verbatim=False, tidy=None)

The base body with the overlay’s values set and its active items applied; added items
go, one line each (*item_format*), under `## additions_heading` at the end (default:
the overlay’s `additions_heading`, else `Added by <its name>`).

An override’s text takes the place of its target with the target’s line end and list
marker; `verbatim` puts it in exactly as written. `tidy` is given the body after
each removal ([`drop_empty_bullets()`](_autosummary/skill.overlay.html.md#skill.overlay.drop_empty_bullets); by default nothing more is done).

```pycon
>>> base = "- One.\n- Two.\n"
>>> two = {"id": "A-1", "kind": "remove", "anchor": {"quote": "Two."}}
>>> apply(base, {"items": [two]}), apply(base, {"items": [two]}, tidy=drop_empty_bullets)
('- One.\n- \n', '- One.\n')
```

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### skill.overlay.apply_frontmatter(base_meta, overlay, \*, limits=None, widens=<function widens>)

*base_meta* with the overlay’s `frontmatter` changes applied, except a change that
widens one of `limits["widening_fields"]` without `approved_by` (the lint says so).

```pycon
>>> apply_frontmatter({"tools": "Read"}, {"frontmatter": {"tools": {"value": "Read, Bash"}}},
...                   limits={"widening_fields": ["tools"]})
{'tools': 'Read'}
```

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### skill.overlay.bold_id_item(item)

An added item as a list line opening with its bold id (unless its text already does).

```pycon
>>> bold_id_item({"id": "A-1", "text": "Weeks start on Saturday."})
'- **A-1** Weeks start on Saturday.'
```

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### skill.overlay.convention_problems(body, `*`, heading='Extension points')

What breaks the conventions a layer addresses a core by, in a skill that is one: a
skill whose `## Extension points` section holds a table. There, a rule ID must open
one line only, and the table must have the `key | default | meaning` shape. A
`|` row in that section outside any table is named. Any other skill is not checked.

```pycon
>>> ext = "## Extension points\n\n| key | default | meaning |\n|---|---|---|\n"
>>> convention_problems(ext + "| `wk` | Mo | week |\n\n- **TR-1** a\n- **TR-1** b\n")
['rule ID TR-1 opens 2 lines: a layer addresses a rule by a unique ID']
>>> convention_problems("## Extension points\n\n| key | value |\n|---|---|\n| `a` | b |\n")[0]
"the Extension points table's header is ['key', 'value'], not key | default | meaning"
>>> convention_problems("1. **COVID-19** a\n2. **COVID-19** b\n")
[]
```

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]

### skill.overlay.drop_empty_bullets(body)

*body* without the lines that hold only a bullet or a full stop, as removing the
words of a whole list item leaves them (a line inside a code fence is kept).

```pycon
>>> drop_empty_bullets("- a\n- \n- .\n- b\n")
'- a\n- b\n'
```

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### skill.overlay.errors(findings)

The findings that stop a render.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)]

### skill.overlay.extension_points(body, `*`, heading='Extension points')

The base’s declared extension points: `{key: {"default", "meaning", "row"}}`.

```pycon
>>> b = "## Extension points\n\n| key | default | meaning |\n|---|---|---|\n| `wk` | Mo | week start |\n"
>>> extension_points(b)["wk"]["default"]
'Mo'
```

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`Any`](https://docs.python.org/3/library/typing.html#typing.Any)]]

### skill.overlay.fenced_lines(lines)

The indices of *lines* inside a fenced code block, its fence lines included.

As CommonMark: a fence closes on the same character, at least as long, with nothing
after it but spaces; a backtick fence’s info string holds no backtick, so

```
``
```

\`\` ``x`` 

```
``
```

\`\` on one line opens nothing. A fence opened on a list item’s line,
indented, or in a quote ends with its container. Unlike CommonMark, a fence that never
closes hides nothing, so a stray fence line never hides the table or rules after it.
Tabs count to the next multiple of four columns, and a fence line indented four columns
or more past the opener is a line of the code, not its end.

```pycon
>>> sorted(fenced_lines(["a", "```py", "b", "```", "c"]))
[1, 2, 3]
>>> sorted(fenced_lines(["````", "```", "x", "```", "````", "y"]))
[0, 1, 2, 3, 4]
>>> sorted(fenced_lines(["```x```", "y"]))
[]
>>> sorted(fenced_lines(["~~~", "z"]))
[]
>>> sorted(fenced_lines(["- ```md", "  x", "  ```", "y"]))
[0, 1, 2]
>>> sorted(fenced_lines(["    ```python", "y", "```"]))
[]
>>> sorted(fenced_lines(["> ```md", "> x", "> ```", "y"]))
[0, 1, 2]
```

* **Return type:**
  [`set`](https://docs.python.org/3/builtins/stdtypes.html#set)[[`int`](https://docs.python.org/3/builtins/functions.html#int)]

### skill.overlay.file_status(path, `*`, marker)

`missing`, `generated` (digest matches), `hand-edited` or `foreign` (no stamp).

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### skill.overlay.finding(level, code, item, message)

One problem, as [`lint()`](_autosummary/skill.overlay.html.md#skill.overlay.lint) reports it unless its host says otherwise.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### skill.overlay.heading_level(line)

The level of a markdown heading line, 0 for any other line.

* **Return type:**
  [`int`](https://docs.python.org/3/builtins/functions.html#int)

### skill.overlay.lint(overlay, base_body, \*, base_meta=None, limits=None, widens=<function widens>, extension_heading='Extension points', finding=<function finding>)

Problems of an overlay against its base: each `{level, code, item, message}`.

`error` stops a render (an unknown key, a missing target, no reason); `warning`
does not (an anchor by quote instead of by rule ID, a mechanic not sent upstream, more
active items than `limits["max_active_items"]`, a widening frontmatter change with
no `approved_by`).

`finding(level, code, item, message)` makes each problem: a host gives its own to
change a level or a code, to return its own type, or to leave a problem out (`None`).

```pycon
>>> strict = lambda level, code, item, message: (
...     None if code == "quote-anchor" else f"{code}: {item}")
>>> item = {"id": "A-1", "kind": "remove", "anchor": {"quote": "x"}, "reason": "r"}
>>> lint({"items": [item]}, "- x\n", finding=strict)
['no-origin: A-1']
```

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)]

### skill.overlay.locate(body, item)

Span an override or remove item acts on: by `rule` ID, or by `anchor` quote.

* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`int`](https://docs.python.org/3/builtins/functions.html#int), [`int`](https://docs.python.org/3/builtins/functions.html#int)] | [`None`](https://docs.python.org/3/builtins/constants.html#None)

### skill.overlay.mark_pattern(marker)

The GENERATED line a host with *marker* writes, as an HTML comment or a `#` one,
whatever version stands after its name: a file stamped by `mytool 0.1` is still its own
after an upgrade. So a host’s name must not itself end in a number standing alone, or in a version (“3b1”). The
digest is group 1 or group 2.

```pycon
>>> bool(mark_pattern("mytool 0.2").search(stamp("a: 1\n", marker="mytool 0.1", source="x")))
True
```

* **Return type:**
  [`Pattern`](https://docs.python.org/3/library/re.html#re.Pattern)

### skill.overlay.rule_ids(body)

Every rule ID a line of *body* opens with, in order (repeats kept), outside fenced
code blocks (an example of a rule is not the rule).

```pycon
>>> rule_ids("- **TR-1** a\n- **TR-2** b\n**TR-1** again\nnot **TR-3** here\n")
['TR-1', 'TR-2', 'TR-1']
>>> rule_ids("```markdown\n- **TR-1** example\n```\n- **TR-1** the rule\n")
['TR-1']
```

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]

### skill.overlay.rule_line(rule_id, `*`, literal=True)

A line that opens with the bold rule ID (a list item, a numbered item or a paragraph).
*literal*: *rule_id* is one ID; `False`: it is a pattern ([`RULE_ID`](_autosummary/skill.overlay.html.md#skill.overlay.RULE_ID): any ID).

* **Return type:**
  [`Pattern`](https://docs.python.org/3/library/re.html#re.Pattern)

### skill.overlay.rule_span(body, rule_id)

Span of the rule whose line starts `**<rule_id>**`, through its continuation lines:
the first such line that [`rule_ids()`](_autosummary/skill.overlay.html.md#skill.overlay.rule_ids) lists, so not an example in a code block.

```pycon
>>> b = "- **TR-1** one\n  more\n- **TR-2** two\n"
>>> s = rule_span(b, "TR-1"); b[s[0]:s[1]]
'- **TR-1** one\n  more\n'
>>> rule_span(b, "TR-9") is None
True
```

* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`int`](https://docs.python.org/3/builtins/functions.html#int), [`int`](https://docs.python.org/3/builtins/functions.html#int)] | [`None`](https://docs.python.org/3/builtins/constants.html#None)

### skill.overlay.section_span(body, heading)

Character span of the section under `heading` (to the next heading of its level).

```pycon
>>> section_span("# A\n## B\nx\n## C\ny\n", "B")
(9, 11)
```

* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`int`](https://docs.python.org/3/builtins/functions.html#int), [`int`](https://docs.python.org/3/builtins/functions.html#int)] | [`None`](https://docs.python.org/3/builtins/constants.html#None)

### skill.overlay.set_values(body, values, `*`, set_by='this layer', heading='Extension points')

*body* with the extension points’ values set in their table rows: each row’s own
line in the section, outside fenced code blocks (never an example of it), with only its
second cell replaced and every other byte of the row kept, between single outer pipes.

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### skill.overlay.stamp(content, `*`, marker, source, comment=('<!--', ' -->'))

*content* with the GENERATED line after its frontmatter: the digest of *content*,
and *source* (what to change instead of this file), in *comment*
(`HASH_COMMENT` for a YAML or TOML file; the stamp is read back in these two
forms only).

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### skill.overlay.unstamp(text, `*`, marker)

`(stored digest, text without the GENERATED line)`; `(None, text)` unstamped.

* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str) | [`None`](https://docs.python.org/3/builtins/constants.html#None), [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]

### skill.overlay.widens(field, base_value, new_value)

Whether changing *field* from *base_value* to *new_value* lets the result do more:
a list of tools (comma-separated or a list) widens when it gains one; any other field
whenever it changes.

* **Return type:**
  [`bool`](https://docs.python.org/3/builtins/functions.html#bool)


# _autosummary/skill.placement.html.md

# skill.placement

Detect a repository’s skill placement method, and move it to another one.

The methods are named in `misc/docs/skill-placement-methods.md` (addaix/skill#8) and
weighed against each other in `misc/docs/skill-placement-guide.md` (addaix/skill#9):

- `repo-skills` (the default): real files in `skills/<name>/` at the repository root;
- `package-data-skills`: real files in `<pkg>/data/skills/<name>/`;
- `wheel-included-skills`: real files in `skills/<name>/`, which the build copies into
  the wheel as `<pkg>/_skills/` (a hatch `force-include` entry).

In every method `.claude/skills/<name>` is a relative symlink to the real folder (the
bridge Claude Code reads). `plugin-marketplace` is additive, so it is not a target.

[`detect_placement()`](_autosummary/skill.placement.html.md#skill.placement.detect_placement) reports what a repository does now; [`plan_migration()`](_autosummary/skill.placement.html.md#skill.placement.plan_migration)
lists the steps to another method without changing anything, and refuses when a step
could not be done safely; [`apply_migration()`](_autosummary/skill.placement.html.md#skill.placement.apply_migration) checks every step first, then runs
them (`git mv`, re-link the bridge, edit `pyproject.toml` where the edit is
mechanical and verified) and checks the result. Bridge links are POSIX symlinks.

```pycon
>>> method_dir("repo-skills")
'skills'
>>> method_dir("package-data-skills", package_dir="src/my_pkg")
'src/my_pkg/data/skills'
```

### Module Attributes

| [`PLACEMENT_METHODS`](_autosummary/skill.placement.html.md#skill.placement.PLACEMENT_METHODS)   | The methods a repository can be moved to, default first.                         |
|----------------------------------------------------------------------|----------------------------------------------------------------------------------|
| [`DEFAULT_METHOD`](_autosummary/skill.placement.html.md#skill.placement.DEFAULT_METHOD)      | The method a package uses unless a reason in the placement guide says otherwise. |

### Functions

| [`method_dir`](_autosummary/skill.placement.html.md#skill.placement.method_dir)(method, \*[, package_dir])     | The repository-relative folder that holds the real skill files of `method`.   |
|--------------------------------------------------------------------------------------------|-------------------------------------------------------------------------------|
| [`detect_placement`](_autosummary/skill.placement.html.md#skill.placement.detect_placement)([repo_root, package])    | The placement method `repo_root` uses now, with any problem found.            |
| [`plan_migration`](_autosummary/skill.placement.html.md#skill.placement.plan_migration)([repo_root, to, package])  | The steps that move `repo_root` to method `to`.                               |
| [`apply_migration`](_autosummary/skill.placement.html.md#skill.placement.apply_migration)([repo_root, to, package]) | Check every step, run them, and return them with the placement after.         |

### Classes

| [`Placement`](_autosummary/skill.placement.html.md#skill.placement.Placement)(repo_root, method[, package, ...])   | What a repository does now: its method, its skills and its bridge links.                                               |
|-------------------------------------------------------------------------------------------------|------------------------------------------------------------------------------------------------------------------------|
| [`Step`](_autosummary/skill.placement.html.md#skill.placement.Step)(kind, detail[, src, dst, content])        | One change [`apply_migration()`](_autosummary/skill.placement.html.md#skill.placement.apply_migration) makes, or a `manual` one it only prints. |

### skill.placement.DEFAULT_METHOD *= 'repo-skills'*

The method a package uses unless a reason in the placement guide says otherwise.

### skill.placement.PLACEMENT_METHODS *= ('repo-skills', 'package-data-skills', 'wheel-included-skills')*

The methods a repository can be moved to, default first.

### *class* skill.placement.Placement(repo_root, method, package=None, package_dir=None, backend=None, skills=dict(), others=list(), linked=list(), bridge=dict(), problems=list())

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

What a repository does now: its method, its skills and its bridge links.

#### bridge *: [dict](https://docs.python.org/3/builtins/stdtypes.html#dict)[[str](https://docs.python.org/3/builtins/stdtypes.html#str), [str](https://docs.python.org/3/builtins/stdtypes.html#str)]*

`{name: link target}` for `.claude/skills` links; `""` for a real folder.

#### *property* duplicates *: [dict](https://docs.python.org/3/builtins/stdtypes.html#dict)[[str](https://docs.python.org/3/builtins/stdtypes.html#str), [list](https://docs.python.org/3/builtins/stdtypes.html#list)[[str](https://docs.python.org/3/builtins/stdtypes.html#str)]]*

Skills with real files in more than one place.

#### linked *: [list](https://docs.python.org/3/builtins/stdtypes.html#list)[[str](https://docs.python.org/3/builtins/stdtypes.html#str)]*

never moved.

* **Type:**
  Skill folders in a placement location that are symlinks

#### method *: [str](https://docs.python.org/3/builtins/stdtypes.html#str)*

One of [`PLACEMENT_METHODS`](_autosummary/skill.placement.html.md#skill.placement.PLACEMENT_METHODS), or `claude-only` (real files only in
`.claude/skills`), `mixed` (more than one location) or `none`.

#### others *: [list](https://docs.python.org/3/builtins/stdtypes.html#list)[[str](https://docs.python.org/3/builtins/stdtypes.html#str)]*

Skill folders outside every placement location (test fixtures, a second
package): reported, never moved.

#### skills *: [dict](https://docs.python.org/3/builtins/stdtypes.html#dict)[[str](https://docs.python.org/3/builtins/stdtypes.html#str), [list](https://docs.python.org/3/builtins/stdtypes.html#list)[[str](https://docs.python.org/3/builtins/stdtypes.html#str)]]*

`{name: [repo-relative folders holding its real files]}`, in placement
locations only.

### *class* skill.placement.Step(kind, detail, src=None, dst=None, content=None)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

One change [`apply_migration()`](_autosummary/skill.placement.html.md#skill.placement.apply_migration) makes, or a `manual` one it only prints.

### skill.placement.apply_migration(repo_root='.', to='repo-skills', `*`, package=None)

Check every step, run them, and return them with the placement after.

The checks of [`plan_migration()`](_autosummary/skill.placement.html.md#skill.placement.plan_migration) run before the first change. Moves use
`git mv` for tracked folders, so history follows. `manual` steps are
returned, not run. Raises `RuntimeError` when the result is not `to` or has
a problem it did not have before, unless a manual step explains why.

* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`Step`](_autosummary/skill.placement.html.md#skill.placement.Step)], [`Placement`](_autosummary/skill.placement.html.md#skill.placement.Placement)]

### skill.placement.detect_placement(repo_root='.', `*`, package=None)

The placement method `repo_root` uses now, with any problem found.

* **Return type:**
  [`Placement`](_autosummary/skill.placement.html.md#skill.placement.Placement)

### skill.placement.method_dir(method, `*`, package_dir=None)

The repository-relative folder that holds the real skill files of `method`.

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### skill.placement.plan_migration(repo_root='.', to='repo-skills', `*`, package=None)

The steps that move `repo_root` to method `to`. Changes nothing.

Raises `ValueError` when a step could not be done safely: a skill with real
files in two places (which copy is real is the maintainer’s call), a
destination that already exists, a real non-skill folder where a bridge link
goes.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`Step`](_autosummary/skill.placement.html.md#skill.placement.Step)]


# _autosummary/skill.profiles.html.md

# skill.profiles

Per-host validation profiles for SKILL.md, and a YAML-safety check.

The open spec’s limits (what `skill.validate()` always checks) are not what
every host enforces. A skill can pass them and still be rejected or truncated by
the host it is shipped to. A [`Profile`](_autosummary/skill.profiles.html.md#skill.profiles.Profile) is data: the frontmatter keys a
host accepts and its description cap. `validate(path, profile='portable')`
adds the checks of that profile on top of the registered validators.

```pycon
>>> sorted(PROFILES)
['claude-code', 'portable', 'spec']
>>> PROFILES['portable'].max_description
200
```

### Module Attributes

| [`SPEC_KEYS`](_autosummary/skill.profiles.html.md#skill.profiles.SPEC_KEYS)   | Frontmatter keys of the open agent-skills specification.   |
|--------------------------------------------------------------|------------------------------------------------------------|

### Functions

| [`check_profile`](_autosummary/skill.profiles.html.md#skill.profiles.check_profile)(\*, keys, description, profile)   | Issues a host profile finds in a skill's top-level `keys` and `description`.                         |
|--------------------------------------------------------------------------------------------------|------------------------------------------------------------------------------------------------------|
| [`check_yaml_safety`](_autosummary/skill.profiles.html.md#skill.profiles.check_yaml_safety)(frontmatter)                  | Flag unquoted top-level values that YAML reads differently from what was meant.                      |
| [`get_profile`](_autosummary/skill.profiles.html.md#skill.profiles.get_profile)(profile)                            | Resolve a profile name (or pass a [`Profile`](_autosummary/skill.profiles.html.md#skill.profiles.Profile) through). |

### Classes

| [`Profile`](_autosummary/skill.profiles.html.md#skill.profiles.Profile)(name[, allowed_keys, max_description])   | What one host enforces on SKILL.md frontmatter.   |
|---------------------------------------------------------------------------------------------------|---------------------------------------------------|

### *class* skill.profiles.Profile(name, allowed_keys=None, max_description=None)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

What one host enforces on SKILL.md frontmatter.

`allowed_keys=None` means the host does not restrict top-level keys.
`max_description=None` means no cap beyond the open spec’s 1024.

### skill.profiles.SPEC_KEYS *= frozenset({'allowed-tools', 'compatibility', 'description', 'license', 'metadata', 'name'})*

Frontmatter keys of the open agent-skills specification.

### skill.profiles.check_profile(`*`, keys, description, profile)

Issues a host profile finds in a skill’s top-level `keys` and `description`.

```pycon
>>> check_profile(keys=['name', 'description', 'model'], description='x' * 201,
...               profile='portable')
['Description exceeds 200 characters for profile portable (201)', "Key 'model' is not accepted by profile portable"]
>>> check_profile(keys=['name'], description='ok', profile='spec')
[]
```

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]

### skill.profiles.check_yaml_safety(frontmatter)

Flag unquoted top-level values that YAML reads differently from what was meant.

A value holding `": "` is read as a new key; one holding `" #"` as a comment
(everything after it is dropped). Quoted values and block scalars are safe.

```pycon
>>> check_yaml_safety('name: x\ndescription: Use when: the user asks')
["description: unquoted value contains ': ' (YAML reads a new key); quote it"]
>>> check_yaml_safety('name: x\ndescription: Fix issue#12 now')
[]
>>> check_yaml_safety('description: Fix this #12')
["description: unquoted value contains ' #' (YAML reads a comment); quote it"]
>>> check_yaml_safety('description: "Use when: fine #1"\nname: x')
[]
```

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]

### skill.profiles.get_profile(profile)

Resolve a profile name (or pass a [`Profile`](_autosummary/skill.profiles.html.md#skill.profiles.Profile) through).

```pycon
>>> get_profile('spec').name
'spec'
>>> get_profile('nope')
Traceback (most recent call last):
...
ValueError: Unknown profile 'nope'; known: claude-code, portable, spec
```

* **Return type:**
  [`Profile`](_autosummary/skill.profiles.html.md#skill.profiles.Profile)


# _autosummary/skill.registry.html.md

# skill.registry

Generic plugin registry with entry point discovery.

### Classes

| [`Registry`](_autosummary/skill.registry.html.md#skill.registry.Registry)(name, \*[, entry_point_group])   | A name-keyed registry of typed objects with lazy entry point discovery.   |
|--------------------------------------------------------------------------------------------|---------------------------------------------------------------------------|

### *class* skill.registry.Registry`T`(name, `*`, entry_point_group=None)

Bases: [`MutableMapping`](https://docs.python.org/3/library/collections.abc.html#collections.abc.MutableMapping), [`Generic`](https://docs.python.org/3/library/typing.html#typing.Generic)[`T`]

A name-keyed registry of typed objects with lazy entry point discovery.

Each `Registry` wraps a dict and can auto-discover plugins registered
via `importlib.metadata` entry points under the group
`skill.<registry_name>`.

```pycon
>>> r = Registry('demo')
>>> r['foo'] = 42
>>> r['foo']
42
>>> list(r)
['foo']
>>> len(r)
1
>>> del r['foo']
>>> len(r)
0
```

#### *property* name *: [str](https://docs.python.org/3/builtins/stdtypes.html#str)*

Registry name (also used to derive the entry point group).

```pycon
>>> Registry('agents').name
'agents'
```

#### register(name, item)

Register an item and return it (usable as a decorator factory).

```pycon
>>> r = Registry('demo')
>>> r.register('x', lambda: 1)
<function ...>
>>> 'x' in r
True
```

* **Return type:**
  `T`


# _autosummary/skill.search.html.md

# skill.search

### skill.search(query, `*`, max_results=10, local_only=False, backends=None)

Search for skills across local index and remote backends.

With `local_only=True`, only searches locally installed skills.
Otherwise, searches both local and remote, with local results first; those of the
remote backends are taken in turn.

```pycon
>>> isinstance(search('test', local_only=True, max_results=0), list)
True
```

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`SkillInfo`](_autosummary/skill.base.html.md#skill.base.SkillInfo)]


# _autosummary/skill.stores.html.md

# skill.stores

Storage layer: LocalSkillStore and SourcedSkillStore via dol.

### Classes

| [`LocalSkillStore`](_autosummary/skill.stores.html.md#skill.stores.LocalSkillStore)([root])   | Filesystem-backed MutableMapping[str, Skill] over the canonical skills directory.   |
|----------------------------------------------------------------------------|-------------------------------------------------------------------------------------|

### *class* skill.stores.LocalSkillStore(root=None)

Bases: [`MutableMapping`](https://docs.python.org/3/library/collections.abc.html#collections.abc.MutableMapping)

Filesystem-backed MutableMapping[str, Skill] over the canonical skills directory.

Keys are canonical `owner/name` strings. Each skill is stored as a
directory containing `SKILL.md` and optional resource subdirectories.

```pycon
>>> import tempfile
>>> store = LocalSkillStore(root=Path(tempfile.mkdtemp()))
>>> len(store)
0
>>> list(store)
[]
```

#### get_source_meta(key)

Read source metadata for a skill, or empty dict if none.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

#### list_info()

Return SkillInfo for all locally stored skills, skipping any that cannot be read, with a warning.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`SkillInfo`](_autosummary/skill.base.html.md#skill.base.SkillInfo)]

#### set_source_meta(key, `*`, url=None, source=None)

Store source metadata (URL, origin) alongside a skill.

* **Return type:**
  [`None`](https://docs.python.org/3/builtins/constants.html#None)


# _autosummary/skill.translate.html.md

# skill.translate

Format translators: SKILL.md <-> agent-specific formats.

### Module Attributes

| [`translators`](_autosummary/skill.translate.html.md#skill.translate.translators)        | Registry of format translators (Skill -> target format string).                  |
|---------------------------------------------------------------------|----------------------------------------------------------------------------------|
| [`translation_losses`](_autosummary/skill.translate.html.md#skill.translate.translation_losses) | Registry of what each lossy format drops (Skill -> lost field names), by format. |

### Functions

| [`from_mdc`](_autosummary/skill.translate.html.md#skill.translate.from_mdc)(content)                     | Import a Cursor `.mdc` file as a Skill.                                          |
|----------------------------------------------------------------------------------------|----------------------------------------------------------------------------------|
| [`lost_fields`](_autosummary/skill.translate.html.md#skill.translate.lost_fields)(skill, \*, target_format) | What translating *skill* to *target_format* drops; `[]` for a lossless format.   |
| [`to_cline_rule`](_autosummary/skill.translate.html.md#skill.translate.to_cline_rule)(skill)                  | Translate a Skill to a Cline rule file (Markdown; always active).                |
| [`to_copilot_instructions`](_autosummary/skill.translate.html.md#skill.translate.to_copilot_instructions)(skill)        | Translate a Skill to GitHub Copilot instructions format.                         |
| [`to_gemini_md`](_autosummary/skill.translate.html.md#skill.translate.to_gemini_md)(skill)                   | Translate a Skill to a section of Gemini CLI's `GEMINI.md`.                      |
| [`to_mdc`](_autosummary/skill.translate.html.md#skill.translate.to_mdc)(skill)                         | Translate a Skill to Cursor `.mdc` format.                                       |
| [`to_windsurf_rule`](_autosummary/skill.translate.html.md#skill.translate.to_windsurf_rule)(skill)               | Translate a Skill to a Windsurf rule, applied when the model judges it relevant. |
| [`translate`](_autosummary/skill.translate.html.md#skill.translate.translate)(skill, \*, target_format)   | Translate a Skill to the specified target format.                                |

### skill.translate.from_mdc(content)

Import a Cursor `.mdc` file as a Skill.

```pycon
>>> content = "---\ndescription: Do things\nglobs: '*.py'\nalwaysApply: false\n---\n# Rules"
>>> s = from_mdc(content)
>>> s.meta.description
'Do things'
>>> s.meta.metadata.get('cursor.globs')
'*.py'
```

Globs as Cursor itself writes them (unquoted, not valid YAML) are kept verbatim:

```pycon
>>> from_mdc("---\nglobs: **/*.py, **/*.ts\n---\nx").meta.metadata['cursor.globs']
'**/*.py, **/*.ts'
```

* **Return type:**
  [`Skill`](_autosummary/skill.base.html.md#skill.base.Skill)

### skill.translate.lost_fields(skill, `*`, target_format)

What translating *skill* to *target_format* drops; `[]` for a lossless format.

```pycon
>>> from skill.base import SkillMeta
>>> s = Skill(meta=SkillMeta(name='t', description='d', license='MIT'), body='x')
>>> lost_fields(s, target_format='mdc')
['license']
>>> lost_fields(s, target_format='skill.md')
[]
```

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]

### skill.translate.to_cline_rule(skill)

Translate a Skill to a Cline rule file (Markdown; always active).

`metadata` key `cline.paths` becomes the `paths` frontmatter that makes the
rule conditional. Lossy: no progressive disclosure, and `allowed-tools`,
`license` and bundled resources are dropped.

```pycon
>>> from skill.base import SkillMeta
>>> s = Skill(meta=SkillMeta(name='lint', description='Lint rules'), body='Use ruff.')
>>> to_cline_rule(s).splitlines()[:3]
['# lint', '', '> Lint rules']
```

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### skill.translate.to_copilot_instructions(skill)

Translate a Skill to GitHub Copilot instructions format.

Produces a Markdown section suitable for appending to
`.github/copilot-instructions.md`. Lossy: no frontmatter support
beyond `applyTo`, no progressive disclosure, no resources.

```pycon
>>> from skill.base import SkillMeta
>>> s = Skill(meta=SkillMeta(name='lint', description='Lint rules'), body='Use ruff.')
>>> md = to_copilot_instructions(s)
>>> '## lint' in md
True
>>> 'Use ruff.' in md
True
```

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### skill.translate.to_gemini_md(skill)

Translate a Skill to a section of Gemini CLI’s `GEMINI.md`.

Lossy: the file is always loaded (no progressive disclosure), and
`allowed-tools`, `license` and bundled resources are dropped.

```pycon
>>> from skill.base import SkillMeta
>>> s = Skill(meta=SkillMeta(name='lint', description='Lint rules'), body='Use ruff.')
>>> to_gemini_md(s).splitlines()[0]
'## lint'
```

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### skill.translate.to_mdc(skill)

Translate a Skill to Cursor `.mdc` format.

Lossy: `allowed-tools`, `license`, bundled resources, and progressive
disclosure semantics are lost.

```pycon
>>> from skill.base import SkillMeta
>>> s = Skill(meta=SkillMeta(name='test', description='Test skill'), body='Do stuff.')
>>> mdc = to_mdc(s)
>>> 'description: Test skill' in mdc
True
>>> 'Do stuff.' in mdc
True
```

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### skill.translate.to_windsurf_rule(skill)

Translate a Skill to a Windsurf rule, applied when the model judges it relevant.

`metadata` keys `windsurf.trigger` (default `model_decision`) and
`windsurf.globs` pass through. Lossy: `allowed-tools`, `license` and
bundled resources are dropped.

```pycon
>>> from skill.base import SkillMeta
>>> s = Skill(meta=SkillMeta(name='lint', description='Lint rules'), body='Use ruff.')
>>> print(to_windsurf_rule(s))
---
trigger: model_decision
description: Lint rules
---

Use ruff.
```

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### skill.translate.translate(skill, `*`, target_format)

Translate a Skill to the specified target format.

```pycon
>>> from skill.base import SkillMeta
>>> s = Skill(meta=SkillMeta(name='x', description='y'), body='z')
>>> 'alwaysApply' in translate(s, target_format='mdc')
True
```

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### skill.translate.translation_losses *: [Registry](_autosummary/skill.registry.html.md#skill.registry.Registry)[[Callable](https://docs.python.org/3/library/collections.abc.html#collections.abc.Callable)[[[Skill](_autosummary/skill.base.html.md#skill.base.Skill)], [list](https://docs.python.org/3/builtins/stdtypes.html#list)[[str](https://docs.python.org/3/builtins/stdtypes.html#str)]]]* *= Registry('translation_losses', keys=['mdc', 'copilot_md', 'gemini_md', 'windsurf_md', 'clinerules_md'])*

Registry of what each lossy format drops (Skill -> lost field names), by format.

The SSOT for lossy down-casts: translators warn from it, and linters (opsward’s
portability check) read it without translating anything.

### skill.translate.translators *: [Registry](_autosummary/skill.registry.html.md#skill.registry.Registry)[[Callable](https://docs.python.org/3/library/collections.abc.html#collections.abc.Callable)[[[Skill](_autosummary/skill.base.html.md#skill.base.Skill)], [str](https://docs.python.org/3/builtins/stdtypes.html#str)]]* *= Registry('translators', keys=['mdc', 'copilot_md', 'gemini_md', 'windsurf_md', 'clinerules_md'])*

Registry of format translators (Skill -> target format string).


# _autosummary/skill.tree.html.md

# skill.tree

The files of a skill folder and one digest over them, for whoever copies skills.

`skill.install` recognises its own copies by this digest, and `skill.layer` tells by it
whether a core changed since a layer was rendered. Both leave out the noise a build leaves
out (`skill.wheel.NEVER_SHIPPED_FILES`, `skill.wheel.NEVER_SHIPPED_DIRS`).

### Functions

| [`file_digest`](_autosummary/skill.tree.html.md#skill.tree.file_digest)(path)   | The SHA-256 of a file's bytes, in hexadecimal.                                                                                                                  |
|----------------------------------------------------------------------|-----------------------------------------------------------------------------------------------------------------------------------------------------------------|
| [`files_digest`](_autosummary/skill.tree.html.md#skill.tree.files_digest)(files) | One digest over files and their relative paths ([`tree_files()`](_autosummary/skill.tree.html.md#skill.tree.tree_files) gives them).                                      |
| [`tree_files`](_autosummary/skill.tree.html.md#skill.tree.tree_files)(root)    | `{relative path: path}` of the files under `root`, without the noise a build leaves out (`.DS_Store`, `__pycache__`, `.pyc`...) and without the install marker. |

### skill.tree.file_digest(path)

The SHA-256 of a file’s bytes, in hexadecimal.

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### skill.tree.files_digest(files)

One digest over files and their relative paths ([`tree_files()`](_autosummary/skill.tree.html.md#skill.tree.tree_files) gives them).

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### skill.tree.tree_files(root)

`{relative path: path}` of the files under `root`, without the noise a build
leaves out (`.DS_Store`, `__pycache__`, `.pyc`…) and without the install marker.
Linked folders are not followed (a copy holds real folders where the source may
hold links: such a copy is told apart by its marker, not by comparison).

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`Path`](https://docs.python.org/3/library/pathlib.html#pathlib.Path)]


# _autosummary/skill.util.html.md

# skill.util

Pure helpers with zero internal imports.

### Module Attributes

| [`INSTALL_MARKER`](_autosummary/skill.util.html.md#skill.util.INSTALL_MARKER)    | The marker file `skill.install` writes into each copy it makes (never shipped).                                                           |
|--------------------------------------------------------------------|-------------------------------------------------------------------------------------------------------------------------------------------|
| [`LAYER_MARKER`](_autosummary/skill.util.html.md#skill.util.LAYER_MARKER)      | The marker file `skill.layer` writes beside the SKILL.md it renders.                                                                      |
| [`RULES_FILE_MARKER`](_autosummary/skill.util.html.md#skill.util.RULES_FILE_MARKER) | The name in the GENERATED line `skill.install` writes into a rules file (Cursor, Windsurf, Cline), by which it knows its own files again. |

### Functions

| [`atomic_write`](_autosummary/skill.util.html.md#skill.util.atomic_write)(path, content)   | Write `content` to `path` atomically via temp-then-rename.         |
|--------------------------------------------------------------------------------|--------------------------------------------------------------------|
| [`find_project_root`](_autosummary/skill.util.html.md#skill.util.find_project_root)([start])    | Walk up from `start` looking for a project root marker.            |
| [`resolve_env_vars`](_autosummary/skill.util.html.md#skill.util.resolve_env_vars)(value)       | Resolve `$VAR` and `${VAR}` references from environment variables. |

### Classes

| [`ParsedKey`](_autosummary/skill.util.html.md#skill.util.ParsedKey)(owner, name)   | A normalized skill key.   |
|---------------------------------------------------------------------------|---------------------------|

### skill.util.INSTALL_MARKER *= '.skill-install.json'*

The marker file `skill.install` writes into each copy it makes (never shipped).

### skill.util.LAYER_MARKER *= '.skill-layer.json'*

The marker file `skill.layer` writes beside the SKILL.md it renders. Not the install
marker: the folder holds the layer’s own source, so it is never an installed copy.

### *class* skill.util.ParsedKey(owner, name)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

A normalized skill key.

```pycon
>>> ParsedKey.from_string('owner/skill-name')
ParsedKey(owner='owner', name='skill-name')
>>> ParsedKey.from_string('Owner/Skill-Name')
ParsedKey(owner='owner', name='skill-name')
>>> ParsedKey.from_string('my-skill')
ParsedKey(owner='_local', name='my-skill')
>>> ParsedKey.from_string('owner/repo/skill-name')
ParsedKey(owner='owner', name='skill-name')
>>> str(ParsedKey(owner='owner', name='skill-name'))
'owner/skill-name'
```

#### *classmethod* from_string(raw)

Parse a raw key string into a normalized ParsedKey.

Supports 1-part (name only), 2-part (owner/name), and 3-part
(owner/repo/name) keys. All parts are lowercased.

* **Return type:**
  [`ParsedKey`](_autosummary/skill.util.html.md#skill.util.ParsedKey)

### skill.util.RULES_FILE_MARKER *= 'skill install'*

The name in the GENERATED line `skill.install` writes into a rules file (Cursor,
Windsurf, Cline), by which it knows its own files again.

### skill.util.atomic_write(path, content)

Write `content` to `path` atomically via temp-then-rename.

```pycon
>>> import tempfile
>>> with tempfile.TemporaryDirectory() as d:
...     p = Path(d) / 'test.txt'
...     atomic_write(p, 'hello')
...     p.read_text()
'hello'
```

* **Return type:**
  [`None`](https://docs.python.org/3/builtins/constants.html#None)

### skill.util.find_project_root(start=None)

Walk up from `start` looking for a project root marker.

```pycon
>>> import tempfile
>>> d = Path(tempfile.mkdtemp()).resolve()
>>> p = d / 'sub' / 'deep'
>>> p.mkdir(parents=True)
>>> (d / '.git').mkdir()
>>> find_project_root(p) == d
True
>>> find_project_root(Path('/nonexistent/path/that/does/not/exist')) is None
True
```

* **Return type:**
  [`Path`](https://docs.python.org/3/library/pathlib.html#pathlib.Path) | [`None`](https://docs.python.org/3/builtins/constants.html#None)

### skill.util.resolve_env_vars(value)

Resolve `$VAR` and `${VAR}` references from environment variables.

```pycon
>>> import os; os.environ['_SKILL_TEST'] = 'hello'
>>> resolve_env_vars('key=$_SKILL_TEST')
'key=hello'
>>> resolve_env_vars('${_SKILL_TEST}/world')
'hello/world'
>>> resolve_env_vars('no vars here')
'no vars here'
```

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)


# _autosummary/skill.wheel.html.md

# skill.wheel

The `wheel-included-skills` placement method: a tested build recipe.

The real skill files live once, in the repository’s top-level `skills/<name>/` (where
`gh skill` and the wider ecosystem look), and the build copies that folder into the
wheel as `<pkg>/_skills/` so a `pip install` carries them too (addaix/skill#8, #31).
The copy exists only in the built wheel, never in the repository, so `gh skill` sees
each skill once; it is a copy, never a symlink, because whether `gh skill` follows a
symlink is unverified.

- [`wheel_skills_config()`](_autosummary/skill.wheel.html.md#skill.wheel.wheel_skills_config) gives the hatchling `pyproject.toml` settings as a dict,
  to merge into an existing file; [`wheel_skills_snippet()`](_autosummary/skill.wheel.html.md#skill.wheel.wheel_skills_snippet) the same as TOML text, for
  a file that has no such table yet, or (setuptools) a `setup.py`, since
  `pyproject.toml` alone cannot keep setuptools’ package discovery and add the
  mapped `<pkg>._skills` package too (addaix/skill#44).
- [`check_wheel_skills()`](_autosummary/skill.wheel.html.md#skill.wheel.check_wheel_skills) checks a built wheel against the repository: every
  `skills/<name>/` file is in the wheel under `<pkg>/_skills/<name>/`, byte for byte,
  every `SKILL.md` exactly once, the repository holds each skill once, and every
  subpackage of the import package is in the wheel too.
- `skill install-from-package <distribution>` then finds `<pkg>/_skills` in the
  installed package (`skill.install.PACKAGE_SKILLS_SUBPATHS`).

```pycon
>>> print(wheel_skills_snippet("my_pkg"))
[tool.hatch.build.targets.wheel.force-include]
"skills" = "my_pkg/_skills"
```

### Module Attributes

| [`WHEEL_SKILLS_DIR`](_autosummary/skill.wheel.html.md#skill.wheel.WHEEL_SKILLS_DIR)   | The folder, inside the import package, that the build copies `skills/` to.   |
|---------------------------------------------------------------------|------------------------------------------------------------------------------|

### Functions

| [`wheel_skills_config`](_autosummary/skill.wheel.html.md#skill.wheel.wheel_skills_config)(package, \*[, backend, ...])   | The `pyproject.toml` settings that put `source` into the wheel as `<package>/<target_dir>`, as a nested dict to merge into the file (with tomlkit, say) rather than append to it.   |
|-----------------------------------------------------------------------------------------------------|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| [`wheel_skills_snippet`](_autosummary/skill.wheel.html.md#skill.wheel.wheel_skills_snippet)(package, \*[, backend, ...])  | The recipe as text.                                                                                                                                                                 |
| [`check_wheel_skills`](_autosummary/skill.wheel.html.md#skill.wheel.check_wheel_skills)(wheel[, repo_root, ...])        | Check a built wheel against the repository it was built from.                                                                                                                       |

### Classes

| [`WheelSkillsReport`](_autosummary/skill.wheel.html.md#skill.wheel.WheelSkillsReport)([skills, problems, warnings])   | What [`check_wheel_skills()`](_autosummary/skill.wheel.html.md#skill.wheel.check_wheel_skills) found.   |
|----------------------------------------------------------------------------------------------------|-------------------------------------------------------------------------------------|

### skill.wheel.WHEEL_SKILLS_DIR *= '_skills'*

The folder, inside the import package, that the build copies `skills/` to.

### *class* skill.wheel.WheelSkillsReport(skills=list(), problems=list(), warnings=list())

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

What [`check_wheel_skills()`](_autosummary/skill.wheel.html.md#skill.wheel.check_wheel_skills) found. `ok` when there are no `problems`;
`warnings` (such as a developer skill shipped to users) do not fail it.

### skill.wheel.check_wheel_skills(wheel, repo_root='.', `*`, package=None, source='skills', target_dir='_skills')

Check a built wheel against the repository it was built from.

Problems (`report.ok` is false):

- a repository skill (`<source>/<name>/`) missing from the wheel, or one of its
  files missing or different in `<package>/<target_dir>/<name>/`;
- a skill whose `SKILL.md` the wheel holds more than once (anywhere), or a
  skill in the wheel’s `<target_dir>` that the repository does not have;
- a skill whose real `SKILL.md` the repository holds in more than one
  non-hidden place (`gh skill` reports duplicates), or a committed copy of the
  in-wheel folder (`<package>/<target_dir>`) in the repository;
- a subpackage of `package` in the repository (a folder with an `__init__.py`)
  that is not in the wheel: a recipe that lists packages by hand leaves the others
  out (addaix/skill#44).

#### WARNING
a skill whose `audience` is `developer` ships to users; a `tests`
(or `test`) subpackage, or one inside it, is not in the wheel (often deliberate).
A missing package is reported once, not once per subpackage under it. When there
are problems and a `setup.py` sits beside a `pyproject.toml` whose
`[tool.setuptools]` sets packages, `packages.find`, `package-dir` or
`package-data` (which override the `setup.py` recipe), the check names them.

`package` defaults to the one import package that has a `<target_dir>` in the
wheel.

* **Return type:**
  [`WheelSkillsReport`](_autosummary/skill.wheel.html.md#skill.wheel.WheelSkillsReport)

### skill.wheel.wheel_skills_config(package, `*`, backend='hatch', source='skills', target_dir='_skills')

The `pyproject.toml` settings that put `source` into the wheel as
`<package>/<target_dir>`, as a nested dict to merge into the file (with tomlkit,
say) rather than append to it.

- `hatch`: `force-include`. hatchling copies the files, following links, and
  skips its built-in excludes (`.DS_Store`, `.pytest_cache`…).
- `setuptools`: not expressible in `pyproject.toml`. An explicit
  `[tool.setuptools] packages` list turns package discovery off, so every
  subpackage would be left out of the wheel, and `[tool.setuptools.packages.find]`
  ignores a `package-dir` entry for a package it does not find, so the skills would
  be. This raises `ValueError` pointing at the `setup.py` recipe of
  [`wheel_skills_snippet()`](_autosummary/skill.wheel.html.md#skill.wheel.wheel_skills_snippet).

The build must see `source`: a wheel built from an sdist (the default of
`python -m build`) needs it in the sdist too.

```pycon
>>> wheel_skills_config("p")
{'tool': {'hatch': {'build': {'targets': {'wheel': {'force-include': {'skills': 'p/_skills'}}}}}}}
```

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### skill.wheel.wheel_skills_snippet(package, `*`, backend='hatch', source='skills', target_dir='_skills')

The recipe as text. hatchling: [`wheel_skills_config()`](_autosummary/skill.wheel.html.md#skill.wheel.wheel_skills_config) as `pyproject.toml`
text, for a file that has none of these tables yet (merge the dict instead when it
has). setuptools: a `setup.py` that keeps package discovery (`find_packages`)
and adds `<package>.<target_dir>` with `source` as its folder; the project’s
metadata stays in `pyproject.toml`, which must then set none of
`[tool.setuptools]` `packages`, `packages.find`, `package-dir` or
`package-data` (each overrides the same `setup.py` setting: move them into
the `setup.py`). setuptools prints a “Package would be ignored” notice for skill
folders whose names are identifiers; they are still shipped as package data. The
`setup.py` is for a flat layout
(`<package>/` at the root); for a `src/` layout pass `where="src"` to
`find_packages` and add `"": "src"` to `package_dir`.

```pycon
>>> print(wheel_skills_snippet("p", backend="setuptools"))
# setup.py: keeps package discovery and adds skills/ to the wheel as p/_skills
from setuptools import find_packages, setup

setup(
    packages=find_packages(include=["p", "p.*"]) + ["p._skills"],
    package_dir={"p._skills": "skills"},
    package_data={"p._skills": ["**/*"]},
)
```

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)


# ai-agents.html.md

# For AI agents

`skill` ships artifacts for coding agents alongside its code. This page lists
them, says where each lives in the repository, and points at the
machine-readable copies of this documentation.

## Skills

Skills are folders holding a `SKILL.md` (the [Agent Skills](https://agentskills.io) format): a description that tells an agent when to use it and a body with the procedure. Install one into your agent with `gh skill` (any host: `--agent claude-code`, `copilot`, `cursor`, `codex`, `gemini`), or use the copy bundled in the wheel.

### `skill-build`

Skill-building tooling for the skill package. Build AI agent skills for any Python package by analyzing its code, tests, and docs. Use this skill when the user wants to create skills for a package, analyze a codebase to suggest what skills would be useful, generate SKILL.md files from existing code/tests/docs, or when someone says things like “make skills for this package”, “what skills should this project have”, “create a skill from this module”, or “generate skills”. Also trigger when the user points at a package and asks for AI-powered interfaces to it.

```bash
gh skill install addaix/skill skill-build --agent claude-code
```

Source: [`skills/skill-build`](https://github.com/addaix/skill/tree/HEAD/skills/skill-build).

### `skill-docs`

Skill documentation tooling for the skill package. Document a project’s AI agent skills in the README and other formats. Use this skill when the user wants to add skills documentation to a README, explain what skills a project offers, write a “Skills” section, generate skill installation instructions, or when asked things like “document the skills”, “add skills to the README”, “how should I present skills to users”, or “write skill usage examples”. Also trigger when updating a README for a package that has skills in .claude/skills/ or {pkg}/data/skills/.

```bash
gh skill install addaix/skill skill-docs --agent claude-code
```

Source: [`skills/skill-docs`](https://github.com/addaix/skill/tree/HEAD/skills/skill-docs).

### `skill-enable`

Ship a Python package’s AI agent skills with `pip install` — and decide WHICH skills to ship. Use when the user asks how to include skills in their package distribution, make skills available after `pip install`, ship SKILL.md files with their package, set up `{pkg}/data/skills/`, configure package-data, add a skills installer/convenience function, or says “how do users get my skills after pip install”, “ship skills with my package”, “distribute skills”, “package skills”, or “enable skills in my library”. Also trigger when working on pyproject.toml and the project has skills to distribute. The overall layout decision (where real files live, the `.claude/skills/` symlink bridge, spec compliance) is owned by **skill-package-setup**; this skill covers the pip-distribution mechanics and audience classification.

```bash
gh skill install addaix/skill skill-enable --agent claude-code
```

Source: [`skills/skill-enable`](https://github.com/addaix/skill/tree/HEAD/skills/skill-enable).

### `skill-manage`

Skill management tooling for the skill package. Search, list, inspect, and manage AI agent skills across agents and projects. Use this skill when the user wants to find skills, see what skills are installed, check where skills are linked, inspect a skill’s contents, install or uninstall skills, compare skills across agents (Claude Code, Cursor, Copilot), or says things like “what skills do I have”, “find a skill for X”, “show me the skill”, “where are my skills”, “install this skill”, “remove that skill”, “list skills”, or “search skills”. Trigger on any skill inventory, discovery, or housekeeping request.

```bash
gh skill install addaix/skill skill-manage --agent claude-code
```

Source: [`skills/skill-manage`](https://github.com/addaix/skill/tree/HEAD/skills/skill-manage).

### `skill-package-setup`

Canonical, agent-agnostic policy for WHERE a package’s AI agent skills live and HOW they are distributed so they’re discoverable by `gh skill` (and any agent host — Copilot, Cursor, Codex, Gemini, Claude) AND, where wanted, shipped with `pip install`. Use this skill to set up skills for a new package, migrate an existing repo to the canonical layout, consolidate skills scattered across `.claude/skills/` / `skills/` / `{pkg}/data/skills/`, make every SKILL.md spec-clean, or answer “where should my package’s skills live”. Also the authority other skills defer to (e.g. wads-skillify). Triggers on “set up skills”, “where should skills live”, “make skills gh-skill installable”, “migrate/restructure the skills layout”, “skillify this repo”. Maintainer skill.

```bash
gh skill install addaix/skill skill-package-setup --agent claude-code
```

Source: [`skills/skill-package-setup`](https://github.com/addaix/skill/tree/HEAD/skills/skill-package-setup).

### `skill-sync`

Skill maintenance tooling for the skill package. Keep AI agent skills in sync with their source package code. Use this skill when a package’s code, API, or behavior has changed and its skills may be outdated, when the user says “update the skills”, “skills are stale”, “sync skills with code”, “refresh skills”, or when you notice that skill instructions reference functions/classes/patterns that no longer exist in the codebase. Also use after major refactors, API changes, or version bumps.

```bash
gh skill install addaix/skill skill-sync --agent claude-code
```

Source: [`skills/skill-sync`](https://github.com/addaix/skill/tree/HEAD/skills/skill-sync).

## Machine-readable documentation

This site publishes the same documentation in forms that fit an agent’s context window:

- [`llms.txt`](https://addaix.github.io/skill/llms.txt): an index of every page with a one-line description ([llms.txt](https://llmstxt.org) format)
- [`skill.md`](https://addaix.github.io/skill/skill.md): the whole documentation as one Markdown file
- `<page>.html.md`: a rendered Markdown twin of every page, advertised from each page’s `<head>` with `<link rel="alternate" type="text/markdown">`
- [`objects.inv`](https://addaix.github.io/skill/objects.inv): the Sphinx inventory: a symbol-to-URL index (`sphobjinv convert plain objects.inv -`)


# about-this-build.html.md

# About this build

This documentation was built on **2026-12-25 04:24 UTC** from commit 5bd9f33 on branch master, for **skill 0.1.56** (from pyproject.toml).

#### WARNING
The documentation and the package may be misaligned:

- The documented version (0.1.56) is behind the latest release on PyPI (0.1.57): `pip install skill` gives newer code than these docs describe.

## Source

|                     |                                          |
|---------------------|------------------------------------------|
| Commit              | 5bd9f332034bddc742469f938c27cdca0b4644ef |
| Branch              | master                                   |
| Tags at this commit | none                                     |
| Working tree        | clean                                    |
| Remote              | https://github.com/addaix/skill          |

## Continuous integration

|              |                                                                               |
|--------------|-------------------------------------------------------------------------------|
| Repository   | addaix/skill                                                                  |
| Run          | 51723898608                                                                   |
| Ref          | refs/heads/master                                                             |
| Event commit | 5bd9f332034bddc742469f938c27cdca0b4644ef (in the history of the built commit) |

## Tools

|          |         |
|----------|---------|
| epythet  | 0.2.32  |
| Sphinx   | 9.1.1   |
| docutils | 0.22.4  |
| Python   | 3.12.16 |

## Configuration as resolved

|               |                                         |
|---------------|-----------------------------------------|
| theme         | auto (Sphinx theme sphinxawesome_theme) |
| accent        | #006c71                                 |
| api_generator | autosummary                             |
| ignore        | tests/, scrap/, examples/               |
| agent_outputs | true                                    |
| aggregates    | md                                      |
| ai_artifacts  | true                                    |

## Package on PyPI

Latest release: 0.1.57, newer than the documented version (0.1.56).

## Reproduce

```bash
git clone https://github.com/addaix/skill && cd skill
git checkout 5bd9f332034bddc742469f938c27cdca0b4644ef
pip install "epythet==0.2.32"
epythet quickstart . --ignore tests/ scrap/ examples/
```

The same data, for machines: build_info.json (schema version 1).


