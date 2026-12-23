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

| [`list_skills`](#skill.list_skills)(\*[, agent_target, scope])   | List locally installed skills, optionally filtered by agent target.    |
|-------------------------------------------------------------------------------------------|------------------------------------------------------------------------|
| [`show`](#skill.show)(key)                                | Read and return a skill by its canonical key.                          |
| [`sources`](#skill.sources)()                                | List registered search backends with their name, homepage, and status. |

### skill.list_skills(`*`, agent_target=None, scope='all')

List locally installed skills, optionally filtered by agent target.

```pycon
>>> isinstance(list_skills(), list)
True
```

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`SkillInfo`](skill.base.html.md#skill.base.SkillInfo)]

### skill.show(key)

Read and return a skill by its canonical key.

Raises KeyError if the skill is not found locally.

* **Return type:**
  [`Skill`](skill.base.html.md#skill.base.Skill)

### skill.sources()

List registered search backends with their name, homepage, and status.

```pycon
>>> isinstance(sources(), list)
True
```

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)]

### Modules

| [`ai`](skill.ai.html.md#module-skill.ai)                                             | Optional AI facade for semantic search and LLM-powered features.                         |
|-----------------------------------------------------------------------------------------------------------------|------------------------------------------------------------------------------------------|
| [`backends`](skill.backends.html.md#module-skill.backends)                                 | Backend protocols and local filesystem backend.                                          |
| [`base`](skill.base.html.md#module-skill.base)                                         | Core data model and SKILL.md parsing.                                                    |
| [`bundled`](skill.bundled.html.md#module-skill.bundled)                                   | Link a package's bundled skills and agents into one or more Claude homes.                |
| [`cli_format`](skill.cli_format.html.md#module-skill.cli_format)                             | Terminal-friendly formatting for CLI output.                                             |
| [`completion`](skill.completion.html.md#module-skill.completion)                             | Shell completion setup and diagnostics.                                                  |
| [`config`](skill.config.html.md#module-skill.config)                                     | Configuration management via platformdirs and TOML.                                      |
| [`create`](skill.create.html.md#skill.create)(name, \*[, description, body, owner, ...]) | Create a new skill and store it locally; `FileExistsError` if the store has it.          |
| [`install`](skill.install.html.md#skill.install)(key, \*[, agent_targets, scope, ...])    | Install a skill into one or more agent target directories.                               |
| [`layer`](skill.layer.html.md#module-skill.layer)                                       | Layer a specialisation over a core skill: core + keyed overlay -> one rendered SKILL.md. |
| [`overlay`](skill.overlay.html.md#module-skill.overlay)                                   | The overlay engine: a markdown base plus a keyed overlay, applied and linted.            |
| [`placement`](skill.placement.html.md#module-skill.placement)                               | Detect a repository's skill placement method, and move it to another one.                |
| [`profiles`](skill.profiles.html.md#module-skill.profiles)                                 | Per-host validation profiles for SKILL.md, and a YAML-safety check.                      |
| [`registry`](skill.registry.html.md#module-skill.registry)                                 | Generic plugin registry with entry point discovery.                                      |
| [`search`](skill.search.html.md#skill.search)(query, \*[, max_results, local_only, ...]) | Search for skills across local index and remote backends.                                |
| [`stores`](skill.stores.html.md#module-skill.stores)                                     | Storage layer: LocalSkillStore and SourcedSkillStore via dol.                            |
| [`translate`](skill.translate.html.md#module-skill.translate)                               | Format translators: SKILL.md <-> agent-specific formats.                                 |
| [`tree`](skill.tree.html.md#module-skill.tree)                                         | The files of a skill folder and one digest over them, for whoever copies skills.         |
| [`util`](skill.util.html.md#module-skill.util)                                         | Pure helpers with zero internal imports.                                                 |
| [`wheel`](skill.wheel.html.md#module-skill.wheel)                                       | The `wheel-included-skills` placement method: a tested build recipe.                     |
