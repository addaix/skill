# skill.layer

Layer a specialisation over a core skill: core + keyed overlay -> one rendered SKILL.md.

A **core** skill is generic (no client, no project). A **specialisation** adapts it for one
client or domain without copying it. The specialisation’s source is a small
`overlay.yaml` in its own skill folder; [`render_skill()`](#skill.layer.render_skill) writes that folder’s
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
instead of living on as a local patch: [`check()`](#skill.layer.check) lists them.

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

| [`RESOURCE_DIRS`](#skill.layer.RESOURCE_DIRS)   | The folders of a core copied beside the rendered SKILL.md.   |
|------------------------------------------------------------------|--------------------------------------------------------------|

### Functions

| [`apply_overlay`](#skill.layer.apply_overlay)(core_body, overlay)               | The core body with the overlay's values set and its items applied.                  |
|--------------------------------------------------------------------------------------------------|-------------------------------------------------------------------------------------|
| [`check`](#skill.layer.check)(skill_dir, \*[, search_dirs])             | Is the rendered skill current? `{status, reasons, findings, upstream}`.             |
| [`core_fingerprint`](#skill.layer.core_fingerprint)(core_dir)                      | A short hash of the core's SKILL.md and resources: changes when the core changes.   |
| [`default_core_dirs`](#skill.layer.default_core_dirs)([project])                    | Where a core named by bare name is looked up, in order.                             |
| [`extension_points`](#skill.layer.extension_points)(body)                          | The core's declared extension points: `{key: {"default", "meaning", "row"}}`.       |
| [`file_status`](#skill.layer.file_status)(path)                               | `missing`, `generated` (hash matches), `hand-edited` or `foreign` (no stamp).       |
| [`find_core`](#skill.layer.find_core)(ref, \*[, search_dirs, relative_to])  | The folder of the core skill `ref`: a path, or a name looked up in search dirs.     |
| [`lint`](#skill.layer.lint)(overlay, core_body)                        | Problems of an overlay against its core: each `{level, code, item, message}`.       |
| [`load_overlay`](#skill.layer.load_overlay)(path)                              | The overlay mapping from `overlay.yaml` (or a skill folder holding one).            |
| [`locate`](#skill.layer.locate)(body, item)                              | Span an override or remove item acts on: by `rule` ID, or by `anchor` quote.        |
| [`render`](#skill.layer.render)(overlay, core_dir)                       | The rendered `SKILL.md` text (stamped) for `overlay` over the core in `core_dir`.   |
| [`render_skill`](#skill.layer.render_skill)(skill_dir, \*[, search_dirs, ...]) | Render `skill_dir/SKILL.md` from its `overlay.yaml` and the core.                   |
| [`rule_span`](#skill.layer.rule_span)(body, rule_id)                        | Span of the rule whose line starts `**<rule_id>**`, through its continuation lines. |
| [`section_span`](#skill.layer.section_span)(body, heading)                     | Character span of the section under `heading` (to the next heading of its level).   |

### skill.layer.RESOURCE_DIRS *= ('references', 'scripts', 'assets')*

The folders of a core copied beside the rendered SKILL.md.

### skill.layer.apply_overlay(core_body, overlay)

The core body with the overlay’s values set and its items applied.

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

### skill.layer.extension_points(body)

The core’s declared extension points: `{key: {"default", "meaning", "row"}}`.

```pycon
>>> b = "## Extension points\n\n| key | default | meaning |\n|---|---|---|\n| `wk` | Mo | week start |\n"
>>> extension_points(b)["wk"]["default"]
'Mo'
```

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`Any`](https://docs.python.org/3/library/typing.html#typing.Any)]]

### skill.layer.file_status(path)

`missing`, `generated` (hash matches), `hand-edited` or `foreign` (no stamp).

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### skill.layer.find_core(ref, `*`, search_dirs=None, relative_to=None)

The folder of the core skill `ref`: a path, or a name looked up in search dirs.

Search order for a name: `search_dirs`, by default [`default_core_dirs()`](#skill.layer.default_core_dirs).

* **Return type:**
  [`Path`](https://docs.python.org/3/library/pathlib.html#pathlib.Path)

### skill.layer.lint(overlay, core_body)

Problems of an overlay against its core: each `{level, code, item, message}`.

`error` stops a render (an unknown key, a missing target, no reason); `warning`
does not (an anchor by quote instead of by rule ID, a mechanic not sent upstream).

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)]

### skill.layer.load_overlay(path)

The overlay mapping from `overlay.yaml` (or a skill folder holding one).

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### skill.layer.locate(body, item)

Span an override or remove item acts on: by `rule` ID, or by `anchor` quote.

* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`int`](https://docs.python.org/3/builtins/functions.html#int), [`int`](https://docs.python.org/3/builtins/functions.html#int)] | [`None`](https://docs.python.org/3/builtins/constants.html#None)

### skill.layer.render(overlay, core_dir)

The rendered `SKILL.md` text (stamped) for `overlay` over the core in `core_dir`.

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### skill.layer.render_skill(skill_dir, `*`, search_dirs=None, force=False, write=True)

Render `skill_dir/SKILL.md` from its `overlay.yaml` and the core.

Refuses (`status: "refused"`) when the lint finds an error, or when the existing
SKILL.md was edited by hand (unless `force`). Returns `{status, path, findings}`.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### skill.layer.rule_span(body, rule_id)

Span of the rule whose line starts `**<rule_id>**`, through its continuation lines.

```pycon
>>> b = "- **TR-1** one\n  more\n- **TR-2** two\n"
>>> s = rule_span(b, "TR-1"); b[s[0]:s[1]]
'- **TR-1** one\n  more\n'
>>> rule_span(b, "TR-9") is None
True
```

* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`int`](https://docs.python.org/3/builtins/functions.html#int), [`int`](https://docs.python.org/3/builtins/functions.html#int)] | [`None`](https://docs.python.org/3/builtins/constants.html#None)

### skill.layer.section_span(body, heading)

Character span of the section under `heading` (to the next heading of its level).

```pycon
>>> section_span("# A\n## B\nx\n## C\ny\n", "B")
(9, 11)
```

* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`int`](https://docs.python.org/3/builtins/functions.html#int), [`int`](https://docs.python.org/3/builtins/functions.html#int)] | [`None`](https://docs.python.org/3/builtins/constants.html#None)
