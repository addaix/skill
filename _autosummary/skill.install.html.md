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
  * **store** ([`LocalSkillStore`](skill.stores.html.md#skill.stores.LocalSkillStore) | [`None`](https://docs.python.org/3/builtins/constants.html#None)) – Skill store to read from. Uses default if None.
* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`Path`](https://docs.python.org/3/library/pathlib.html#pathlib.Path)]
