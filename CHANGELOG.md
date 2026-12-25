# Changelog

## [0.1.57] - 2026-12-25

- uninstall_bundled: take back what install_bundled placed, and tell what is no longer shipped ([#86](https://github.com/addaix/skill/pull/86))

## [0.1.56] - 2026-12-25

- install keeps edits in a skill's section of a shared rules file ([#85](https://github.com/addaix/skill/pull/85))

## [0.1.55] - 2026-12-25

- A skill that search finds on GitHub says how to install it ([#84](https://github.com/addaix/skill/pull/84))

## [0.1.54] - 2026-12-25

- Drop two settings that nothing reads ([#83](https://github.com/addaix/skill/pull/83))

## [0.1.53] - 2026-12-24

- Installers read the configured scope and method ([#79](https://github.com/addaix/skill/pull/79))

## [0.1.52] - 2026-12-24

- install_bundled: an unedited copy follows its package, an edited one stays ([#77](https://github.com/addaix/skill/pull/77))

## [0.1.51] - 2026-12-24

- search asks every backend ([#78](https://github.com/addaix/skill/pull/78))

## [0.1.50] - 2026-12-24

- Install keeps a rules file it did not write ([#76](https://github.com/addaix/skill/pull/76))

## [0.1.49] - 2026-12-24

- Closed skills folders are told, and the line of a forgotten colon ([#75](https://github.com/addaix/skill/pull/75))

## [0.1.48] - 2026-12-24

- Skip a skill that cannot be read, with a message, and go on with the others ([#74](https://github.com/addaix/skill/pull/74))

## [0.1.47] - 2026-12-23

- create and scaffold only make new skills ([#73](https://github.com/addaix/skill/pull/73))

## [0.1.46] - 2026-12-22

- An override keeps its rule's list marker and line end, and a rule is found whatever the line ends ([#71](https://github.com/addaix/skill/issues/71), [#65](https://github.com/addaix/skill/issues/65)) ([#72](https://github.com/addaix/skill/pull/72))

## [0.1.45] - 2026-12-22

- The overlay lint names malformed anchors, ids and rules; a stamp survives any version of its host ([#69](https://github.com/addaix/skill/issues/69)) ([#70](https://github.com/addaix/skill/pull/70))

## [0.1.44] - 2026-12-22

- overlay: the knobs a second host needs to use the engine ([#60](https://github.com/addaix/skill/issues/60)) ([#68](https://github.com/addaix/skill/pull/68))

## [0.1.43] - 2026-12-22

- layer: its own marker file, one tree digest shared with install ([#58](https://github.com/addaix/skill/issues/58)) ([#67](https://github.com/addaix/skill/pull/67))

## [0.1.42] - 2026-12-22

- skill-build: trigger asks, recording a run, and the Vercel link ([#63](https://github.com/addaix/skill/issues/63)) ([#66](https://github.com/addaix/skill/pull/66))

## [0.1.41] - 2026-12-22

- overlay: fences are read by columns, stray openers in linear time, and a lone CR ends a line ([#64](https://github.com/addaix/skill/pull/64))

## [0.1.40] - 2026-12-21

- skill-build: have a new skill examined and routed ([#62](https://github.com/addaix/skill/pull/62))

## [0.1.39] - 2026-12-21

- layer: split the host-agnostic overlay engine out into skill.overlay ([#59](https://github.com/addaix/skill/pull/59))

## [0.1.38] - 2026-12-19

- layer: render a specialisation of a core skill from a keyed overlay ([#56](https://github.com/addaix/skill/pull/56))

## [0.1.37] - 2026-12-17

- skill-package-setup: how a person calls an uploaded skill in a claude.ai chat (/ menu, not +)

## [0.1.36] - 2026-12-17

- skill-package-setup: current claude.ai install path for a skill zip (Plugins > Add > Upload plugin); check the help article before writing steps

## [0.1.9] - 2026-06-13

### Added

- feat(skills): adopt canonical gh-skill layout; skill-package-setup as authority ([#5](https://github.com/thorwhalen/skill/pull/5))

## [0.1.8] - 2026-06-04

### Added

- feat(base): preserve unknown/namespaced frontmatter keys on round-trip ([#3](https://github.com/thorwhalen/skill/pull/3))

## [0.1.7] - 2026-05-14

- chore(ci): bump action pins to checkout@v6, setup-uv@v7

## [0.1.6] - 2026-04-14

### Added

- feat: Add audience field to distinguish consumer vs developer skills

## [0.1.5] - 2026-04-02

### Added

- feat: Add 5 AI agent skills for the skill package

## [0.1.4] - 2026-03-31

### Added

- feat: Add new skill backends for Smithery, Composio, Awesome List, and SkillsDirectory

## [0.1.3] - 2026-03-26

### Added

- feat: add sources command, URL display, and dependency checking

## [0.1.2] - 2026-03-26

### Added

- feat: add terminal-friendly formatting for CLI output

## [0.1.1] - 2026-03-26

- added homepage in pyproject
- 0.0.7:
- add docs/* to .gitignore
- 0.0.6:
- 0.0.5:
- None: fix: *.ipynb linguist-documentation in .gitattributes
- 0.0.3
- .gitignore
- 0.0.2

### Added

- feat: add link-skills command and shell completion ([#1](https://github.com/thorwhalen/skill/pull/1))
- feat: full skill package implementation with plugin registry system
- feat: added docs and a convenient  class

## 0.1.0 (2026-03-19)

Initial implementation of the `skill` package.

### Added

- **Core data model** (`skill.base`): `Skill`, `SkillMeta`, `SkillInfo` dataclasses and SKILL.md parsing/rendering.
- **Storage layer** (`skill.stores`): `LocalSkillStore` — filesystem-backed `MutableMapping[str, Skill]`.
- **Plugin registry** (`skill.registry`): Generic `Registry[T]` class (a `MutableMapping` with lazy entry point discovery) powering four extension points:
  - `skill.install.agent_targets` — agent target definitions (Claude Code, Cursor, Copilot built-in)
  - `skill.translate.translators` — format translators (`.mdc`, `copilot-instructions.md` built-in)
  - `skill.search.backends` — remote skill sources (GitHub built-in)
  - `skill.create.validators` — pluggable validation rules (4 built-in validators)
- **Installation** (`skill.install`): Symlink/copy skills into agent target directories with format translation. Supports project and global scope.
- **Translation** (`skill.translate`): SKILL.md ↔ Cursor `.mdc` and SKILL.md → Copilot instructions, with lossy-field warnings.
- **Search** (`skill.search`): Local keyword search + remote GitHub Code Search API.
- **Backends** (`skill.backends`): `SkillSource` protocol, `LocalDirSource`, and `GitHubSkillSource` with injectable HTTP client.
- **Creation & validation** (`skill.create`): `create()`, `scaffold()`, `validate()` with registry-based validators.
- **Configuration** (`skill.config`): TOML config via `platformdirs`, zero-config first run, `$ENV_VAR` resolution.
- **AI facade** (`skill.ai`): Optional, lazy-loading AI provider facade (aisuite → anthropic → openai).
- **CLI** (`skill.__main__`): `argh`-based CLI exposing the same functions as the Python API.
- **Entry point support**: Third-party packages can register plugins via `pyproject.toml` entry points under `skill.*` groups.
