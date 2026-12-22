# skill.overlay

The overlay engine: a markdown base plus a keyed overlay, applied and linted.

Host-agnostic: it knows markdown bodies, rule IDs, anchors, extension points, items
(add / override / remove), a frontmatter block and the GENERATED stamp, and nothing about
where the base or the overlay live. [`skill.layer`](skill.layer.html.md#module-skill.layer) is its SKILL.md host (a core skill
plus `overlay.yaml`); another host (a role-agent renderer with the same base-plus-overlay
design, say) imports these functions and passes its own parts as keyword arguments:

- `additions_heading` and `item_format`: how added items are written;
- `limits`: `max_active_items` (a budget the lint warns past) and `widening_fields`
  (frontmatter fields a change may only widen with `approved_by`), with `widens` to say
  what widening means for a field;
- `finding`: what the lint makes of each problem (the host’s own shape, codes and levels),
  or `None` for one the host does not mind;
- `verbatim` and `tidy`: whether an override goes in exactly as written, and what to do
  with the body after a removal ([`drop_empty_bullets()`](#skill.overlay.drop_empty_bullets));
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

| [`EXTENSION_COLUMNS`](#skill.overlay.EXTENSION_COLUMNS)   | The columns of an `## Extension points` table, in order.                     |
|----------------------------------------------------------------------|------------------------------------------------------------------------------|
| [`RULE_ID`](#skill.overlay.RULE_ID)             | What a rule ID looks like where a line starts with one in bold (`**TR-3**`). |
| [`FRONTMATTER_KEYS`](#skill.overlay.FRONTMATTER_KEYS)    | The fields of one `frontmatter:` change.                                     |
| [`TOOL_LIST_FIELDS`](#skill.overlay.TOOL_LIST_FIELDS)    | they widen when they gain one.                                               |
| [`HTML_COMMENT`](#skill.overlay.HTML_COMMENT)        | in markdown, and in a YAML or TOML file.                                     |

### Functions

| [`active`](#skill.overlay.active)(overlay)                                  | The overlay's items with status `active` (the default).                                                                                                                                                                                                         |
|---------------------------------------------------------------------------------------------------|-----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| [`apply`](#skill.overlay.apply)(base_body, overlay, \*[, ...])             | The base body with the overlay's values set and its active items applied; added items go, one line each (*item_format*), under `## additions_heading` at the end (default: the overlay's `additions_heading`, else `Added by <its name>`).                      |
| [`apply_frontmatter`](#skill.overlay.apply_frontmatter)(base_meta, overlay, \*[, ...]) | *base_meta* with the overlay's `frontmatter` changes applied, except a change that widens one of `limits["widening_fields"]` without `approved_by` (the lint says so).                                                                                          |
| [`bold_id_item`](#skill.overlay.bold_id_item)(item)                               | An added item as a list line opening with its bold id (unless its text already does).                                                                                                                                                                           |
| [`convention_problems`](#skill.overlay.convention_problems)(body, \*[, heading])         | What breaks the conventions a layer addresses a core by, in a skill that is one: a skill whose `## Extension points` section holds a table.                                                                                                                     |
| [`drop_empty_bullets`](#skill.overlay.drop_empty_bullets)(body)                         | *body* without the lines that hold only a bullet or a full stop, as removing the words of a whole list item leaves them (a line inside a code fence is kept).                                                                                                   |
| [`errors`](#skill.overlay.errors)(findings)                                 | The findings that stop a render.                                                                                                                                                                                                                                |
| [`extension_points`](#skill.overlay.extension_points)(body, \*[, heading])            | The base's declared extension points: `{key: {"default", "meaning", "row"}}`.                                                                                                                                                                                   |
| [`fenced_lines`](#skill.overlay.fenced_lines)(lines)                              | The indices of *lines* inside a fenced code block, its fence lines included.                                                                                                                                                                                    |
| [`file_status`](#skill.overlay.file_status)(path, \*, marker)                    | `missing`, `generated` (digest matches), `hand-edited` or `foreign` (no stamp).                                                                                                                                                                                 |
| [`finding`](#skill.overlay.finding)(level, code, item, message)              | One problem, as [`lint()`](#skill.overlay.lint) reports it unless its host says otherwise.                                                                                                                                              |
| [`heading_level`](#skill.overlay.heading_level)(line)                              | The level of a markdown heading line, 0 for any other line.                                                                                                                                                                                                     |
| [`lint`](#skill.overlay.lint)(overlay, base_body, \*[, base_meta, ...])   | Problems of an overlay against its base: each `{level, code, item, message}`.                                                                                                                                                                                   |
| [`locate`](#skill.overlay.locate)(body, item)                               | Span an override or remove item acts on: by `rule` ID, or by `anchor` quote.                                                                                                                                                                                    |
| [`mark_pattern`](#skill.overlay.mark_pattern)(marker)                             | The GENERATED line a host with *marker* writes, as an HTML comment or a `#` one, whatever version stands after its name: a file stamped by `mytool 0.1` is still its own after an upgrade.                                                                      |
| [`rule_ids`](#skill.overlay.rule_ids)(body)                                   | Every rule ID a line of *body* opens with, in order (repeats kept), outside fenced code blocks (an example of a rule is not the rule).                                                                                                                          |
| [`rule_line`](#skill.overlay.rule_line)(rule_id, \*[, literal])                | A line that opens with the bold rule ID (a list item, a numbered item or a paragraph).                                                                                                                                                                          |
| [`rule_span`](#skill.overlay.rule_span)(body, rule_id)                         | Span of the rule whose line starts `**<rule_id>**`, through its continuation lines: the first such line that [`rule_ids()`](#skill.overlay.rule_ids) lists, so not an example in a code block.                                              |
| [`section_span`](#skill.overlay.section_span)(body, heading)                      | Character span of the section under `heading` (to the next heading of its level).                                                                                                                                                                               |
| [`set_values`](#skill.overlay.set_values)(body, values, \*[, set_by, heading])  | *body* with the extension points' values set in their table rows: each row's own line in the section, outside fenced code blocks (never an example of it), with only its second cell replaced and every other byte of the row kept, between single outer pipes. |
| `sha256_text`(text)                                                                               |                                                                                                                                                                                                                                                                 |
| [`stamp`](#skill.overlay.stamp)(content, \*, marker, source[, comment])    | *content* with the GENERATED line after its frontmatter: the digest of *content*, and *source* (what to change instead of this file), in *comment* (`HASH_COMMENT` for a YAML or TOML file; the stamp is read back in these two forms only).                    |
| [`unstamp`](#skill.overlay.unstamp)(text, \*, marker)                        | `(stored digest, text without the GENERATED line)`; `(None, text)` unstamped.                                                                                                                                                                                   |
| [`widens`](#skill.overlay.widens)(field, base_value, new_value)             | Whether changing *field* from *base_value* to *new_value* lets the result do more: a list of tools (comma-separated or a list) widens when it gains one; any other field whenever it changes.                                                                   |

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
each removal ([`drop_empty_bullets()`](#skill.overlay.drop_empty_bullets); by default nothing more is done).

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

One problem, as [`lint()`](#skill.overlay.lint) reports it unless its host says otherwise.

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
*literal*: *rule_id* is one ID; `False`: it is a pattern ([`RULE_ID`](#skill.overlay.RULE_ID): any ID).

* **Return type:**
  [`Pattern`](https://docs.python.org/3/library/re.html#re.Pattern)

### skill.overlay.rule_span(body, rule_id)

Span of the rule whose line starts `**<rule_id>**`, through its continuation lines:
the first such line that [`rule_ids()`](#skill.overlay.rule_ids) lists, so not an example in a code block.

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
