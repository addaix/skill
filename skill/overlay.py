"""The overlay engine: a markdown base plus a keyed overlay, applied and linted.

Host-agnostic: it knows markdown bodies, rule IDs, anchors, extension points, items
(add / override / remove), a frontmatter block and the GENERATED stamp, and nothing about
where the base or the overlay live. :mod:`skill.layer` is its SKILL.md host (a core skill
plus ``overlay.yaml``); another host (a role-agent renderer with the same base-plus-overlay
design, say) imports these functions and passes its own parts as keyword arguments:

- ``additions_heading`` and ``item_format``: how added items are written;
- ``limits``: ``max_active_items`` (a budget the lint warns past) and ``widening_fields``
  (frontmatter fields a change may only widen with ``approved_by``), with ``widens`` to say
  what widening means for a field;
- ``finding``: what the lint makes of each problem (the host's own shape, codes and levels),
  or ``None`` for one the host does not mind;
- ``verbatim`` and ``tidy``: whether an override goes in exactly as written, and what to do
  with the body after a removal (:func:`drop_empty_bullets`);
- ``marker`` and ``comment``: the name in the GENERATED line, so each host recognises its own
  files (a version after the name may change), and the comment that line is written in.

An overlay is a mapping::

    set: {key: value}               # values for the base's ## Extension points
    items:                          # each with id, kind, reason, origin, status, class
      - {id: X-1, kind: add, text: "..."}
      - {id: X-2, kind: override, rule: TR-4, text: "**TR-4** ..."}
      - {id: X-3, kind: remove, anchor: {heading: Rules, quote: "..."}}
    frontmatter:                    # per field: value, reason, origin, approved_by
      tools: {value: "Read, Bash", reason: "...", origin: "...", approved_by: "owner"}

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
<BLANKLINE>
- **TR-1** Trips are half-open intervals.
<BLANKLINE>
## Added
<BLANKLINE>
- **A-2** Weeks start on Saturday.
<BLANKLINE>
>>> lint(overlay, base)
[]
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

ITEM_STATUSES = ("proposed", "active", "retired")
ITEM_KINDS = ("add", "override", "remove")
ITEM_CLASSES = ("instance", "mechanic")
EXTENSION_HEADING = "Extension points"
#: The columns of an ``## Extension points`` table, in order.
EXTENSION_COLUMNS = ("key", "default", "meaning")
#: What a rule ID looks like where a line starts with one in bold (``**TR-3**``).
RULE_ID = r"[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)*-\d+"
#: The fields of one ``frontmatter:`` change.
FRONTMATTER_KEYS = ("value", "reason", "origin")
#: Frontmatter fields that hold a list of tools: they widen when they gain one.
TOOL_LIST_FIELDS = ("tools", "allowed-tools", "allowed_tools")

Finding = dict  # {"level", "code", "item", "message"}

#: How the GENERATED line opens and closes: in markdown, and in a YAML or TOML file.
HTML_COMMENT = ("<!--", " -->")
HASH_COMMENT = ("#", "")


# --------------------------------------------------------------------------- locating


def heading_level(line: str) -> int:
    """The level of a markdown heading line, 0 for any other line."""
    m = re.match(r"^(#{1,6})\s", line)
    return len(m.group(1)) if m else 0


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lstrip("#").strip()).casefold()


def section_span(body: str, heading: str | None) -> tuple[int, int] | None:
    """Character span of the section under ``heading`` (to the next heading of its level).

    >>> section_span("# A\\n## B\\nx\\n## C\\ny\\n", "B")
    (9, 11)
    """
    if not heading:
        return 0, len(body)
    offset, start, level = 0, None, 0
    for line in body.splitlines(keepends=True):
        lvl = heading_level(line)
        if start is None and lvl and _norm(line) == _norm(heading):
            start, level = offset + len(line), lvl
        elif start is not None and lvl and lvl <= level:
            return start, offset
        offset += len(line)
    return (start, len(body)) if start is not None else None


#: What makes a line a list item: a bullet or a number, then a blank (``**TR-1**`` opens with
#: bold text, not with a bullet).
_ITEM_MARKER = r"(?:[-*+]|\d+[.)])[ \t]+"
_MARKED = re.compile(rf"[ \t]*{_ITEM_MARKER}")


def rule_line(rule_id: str, *, literal: bool = True) -> re.Pattern:
    """A line that opens with the bold rule ID (a list item, a numbered item or a paragraph).
    *literal*: *rule_id* is one ID; ``False``: it is a pattern (:data:`RULE_ID`: any ID)."""
    rid = re.escape(rule_id) if literal else rule_id
    return re.compile(
        rf"^(?P<indent>[ \t]*)(?:{_ITEM_MARKER})?\*\*(?P<id>{rid})\*\*",
        re.MULTILINE,
    )


#: A fence opener: any indentation, after any list markers or quote marks (SKILL.md
#: examples nested in lists are fenced so), the fence, its info string.
_FENCE_OPEN = re.compile(
    r"^(?:[ \t]*(?:[-*+]|\d+[.)]|>)(?=[ \t]))*[ \t]*(?P<fence>`{3,}|~{3,})(?P<info>.*)$"
)
#: A closing fence: any indentation, no list marker, nothing after it but spaces.
_FENCE_CLOSE = re.compile(r"^[ \t]*(?P<fence>`{3,}|~{3,})[ \t]*$")
_QUOTE = re.compile(r"^[ \t]*>[ \t]?")


#: Markdown reads a tab as the spaces to the next multiple of this column.
_TAB = 4


def _columns(blank: str) -> int:
    """How many columns *blank* (what stands before a line's text) takes, tabs expanded."""
    return len(blank.expandtabs(_TAB))


@dataclass(frozen=True)
class _Fence:
    """An opened fence: what it takes to close it, and where its container ends."""

    char: str
    length: int
    col: int
    floor: int
    quoted: bool

    @classmethod
    def opened_by(cls, line: str) -> _Fence | None:
        quoted = bool(_QUOTE.match(line))
        line = _QUOTE.sub("", line, count=1)
        m = _FENCE_OPEN.match(line)
        if not m or (m["fence"][0] == "`" and "`" in m["info"]):
            return None
        before = line[: m.start("fence")]
        col = _columns(before)
        # a fence at the margin (up to three spaces, no marker) lives until it closes; one
        # in a list item or indented further lives while the lines stay indented that far
        floor = 0 if col <= 3 and not before.strip() else col
        return cls(m["fence"][0], len(m["fence"]), col, floor, quoted)

    def end(self, lines: Sequence[str], i: int) -> tuple[int, bool]:
        """``(j, closed)`` for this fence, opened on line *i*: the line that closes it, or
        (not closed) the one that ends its container: its list item, its indented block, its
        quote, or the text."""
        for j in range(i + 1, len(lines)):
            line = lines[j]
            if self.quoted:
                if not _QUOTE.match(line):
                    return j, False
                line = _QUOTE.sub("", line, count=1)
            if not line.strip():
                continue
            indent = _columns(line[: len(line) - len(line.lstrip(" \t"))])
            close = _FENCE_CLOSE.match(line)
            if (
                close
                and close["fence"][0] == self.char
                and len(close["fence"]) >= self.length
                # deeper, it is a line of the code; counted from the opener's own column, for
                # the sake of list items, so an opener indented one to three spaces is closed
                # by a fence line that far in, where Markdown would read it as code
                and indent < self.col + _TAB
            ):
                return j, True
            if indent < self.floor:
                return j, False
        return len(lines), False


def fenced_lines(lines: Sequence[str]) -> set[int]:
    """The indices of *lines* inside a fenced code block, its fence lines included.

    As CommonMark: a fence closes on the same character, at least as long, with nothing
    after it but spaces; a backtick fence's info string holds no backtick, so
    ```` ```x``` ```` on one line opens nothing. A fence opened on a list item's line,
    indented, or in a quote ends with its container. Unlike CommonMark, a fence that never
    closes hides nothing, so a stray fence line never hides the table or rules after it.
    Tabs count to the next multiple of four columns, and a fence line indented four columns
    or more past the opener is a line of the code, not its end.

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
    """
    return {i for block in _code_blocks(lines) for i in block}


def _code_blocks(lines: Sequence[str]) -> list[range]:
    """The fenced code blocks of *lines*, each the range of its lines, as
    :func:`fenced_lines` reads them."""
    blocks: list[range] = []
    # an unclosed fence: how far it was looked for, and its length. A like one opened before
    # that line, as long or longer, is not closed either, so a run of stray openers is read
    # once, not once from each of them
    unclosed: dict[tuple, tuple[int, int]] = {}
    i = 0
    while i < len(lines):
        fence = _Fence.opened_by(lines[i])
        if fence is None:
            i += 1
            continue
        like = (fence.char, fence.col, fence.floor, fence.quoted)
        reach, length = unclosed.get(like, (0, 0))
        if i < reach and fence.length >= length:
            i += 1
            continue
        end, closed = fence.end(lines, i)
        if not closed:
            unclosed[like] = (end, fence.length)
            i += 1
            continue
        blocks.append(range(i, end + 1))
        i = end + 1
    return blocks


def rule_ids(body: str) -> list[str]:
    """Every rule ID a line of *body* opens with, in order (repeats kept), outside fenced
    code blocks (an example of a rule is not the rule).

    >>> rule_ids("- **TR-1** a\\n- **TR-2** b\\n**TR-1** again\\nnot **TR-3** here\\n")
    ['TR-1', 'TR-2', 'TR-1']
    >>> rule_ids("```markdown\\n- **TR-1** example\\n```\\n- **TR-1** the rule\\n")
    ['TR-1']
    """
    lines = _lines(body)
    skip = fenced_lines(lines)
    pattern = rule_line(RULE_ID, literal=False)
    return [
        m["id"]
        for i, line in enumerate(lines)
        if i not in skip
        for m in [pattern.match(line)]
        if m
    ]


def _indent(line: str) -> int:
    return len(line) - len(line.lstrip())


def _rule_lines(body: str, rule_id: str) -> list[int]:
    """The numbers of the lines that open with *rule_id*, outside fenced code blocks."""
    lines, pattern = _lines(body), rule_line(rule_id)
    found = [i for i, line in enumerate(lines) if pattern.match(line)]
    skip = fenced_lines(lines) if found else ()
    return [i for i in found if i not in skip]


def rule_span(body: str, rule_id: str) -> tuple[int, int] | None:
    """Span of the rule whose line starts ``**<rule_id>**``, through its continuation lines:
    the first such line that :func:`rule_ids` lists, so not an example in a code block.

    >>> b = "- **TR-1** one\\n  more\\n- **TR-2** two\\n"
    >>> s = rule_span(b, "TR-1"); b[s[0]:s[1]]
    '- **TR-1** one\\n  more\\n'
    >>> rule_span(b, "TR-9") is None
    True
    """
    at = _rule_lines(body, rule_id)
    if not at:
        return None
    lines = _lines(body, keepends=True)
    texts = [ln.rstrip("\r\n") for ln in lines]
    first = at[0]
    indent = len(rule_line(rule_id).match(texts[first])["indent"])
    last = first + 1
    # the lines of the rule's own code go with it, whatever they look like, or half a fence
    # would stay behind: those of a block at the margin, but for its first; those of a block
    # in the item only while they are in it, as one that never closes ends with the item
    code = {
        i: _indent(texts[block[0]]) > indent
        for block in _code_blocks(texts)
        for i in block[1:]
    }
    for i, line in enumerate(texts[first + 1 :], first + 1):
        stripped = line.lstrip()
        outside = len(line) - len(stripped) <= indent
        if i in code and not (code[i] and outside and stripped):
            last += 1
            continue
        if not stripped or heading_level(stripped):
            break
        if outside and (_MARKED.match(stripped) or "**" in stripped[:4]):
            break
        last += 1
    start = sum(map(len, lines[:first]))
    return start, start + sum(map(len, lines[first:last]))


def locate(body: str, item: Mapping) -> tuple[int, int] | None:
    """Span an override or remove item acts on: by ``rule`` ID, or by ``anchor`` quote."""
    if rule := _written(item, "rule"):
        return rule_span(body, rule)
    anchor = item.get("anchor")
    quote = _quote(item)
    if not quote:
        return None
    span = section_span(body, _written(anchor, "heading") or None)
    if span is None:
        return None
    at = body.find(quote, *span)
    return (at, at + len(quote)) if at >= 0 else None


def _quote(item: Mapping) -> str:
    """The passage an item is anchored by; empty when its ``anchor`` is none (a bare string,
    a list)."""
    anchor = item.get("anchor")
    if not isinstance(anchor, Mapping) or not isinstance(
        anchor.get("heading"), (str, type(None))
    ):
        return ""
    return _written(anchor, "quote")


def _written(item: Mapping, key: str) -> str:
    """The text *item* has at *key*; empty for what is no text (YAML's ``3``, ``no``, a list)."""
    value = item.get(key)
    return value if isinstance(value, str) else ""


def _split_row(line: str) -> list[str]:
    r"""A table row's cells as written (spaces kept), split on the pipes that are not
    escaped: as on GitHub, a pipe inside a cell, code spans included, is written ``\|``.

    >>> _split_row("| `a\\|b` | x | `C:\\` |")
    [' `a\\|b` ', ' x ', ' `C:\\` ']
    """
    row = line.strip()
    if row.startswith("|"):
        row = row[1:]
    if row.endswith("|") and not row.endswith("\\|"):
        row = row[:-1]
    return re.split(r"(?<!\\)\|", row)


def _cells(line: str) -> list[str]:
    """A table row's cells, stripped (:func:`_split_row`)."""
    return [c.strip() for c in _split_row(line)]


def _is_rule_row(cells: list[str]) -> bool:
    return len(cells) >= 2 and all(c and set(c) <= set("-: ") for c in cells)


_LINE = re.compile(r"[^\r\n]*(?:\r\n|\r|\n)|[^\r\n]+")


def _lines(text: str, *, keepends: bool = False) -> list[str]:
    """*text*'s lines, split where markdown splits them: on ``\\n``, ``\\r\\n`` or a lone
    ``\\r`` (a form feed or a line separator inside a row is part of it).

    >>> _lines("a\\x0cb\\nc\\n"), _lines("a\\r\\nb\\rc", keepends=True)
    (['a\\x0cb', 'c'], ['a\\r\\n', 'b\\r', 'c'])
    """
    lines = _LINE.findall(text)
    return lines if keepends else [ln.rstrip("\r\n") for ln in lines]


def _section_lines(body: str, heading: str) -> list[str] | None:
    """The lines of the section under *heading* outside fenced code blocks (an example
    table is not the table); ``None`` when there is no such section."""
    span = section_span(body, heading)
    if span is None:
        return None
    lines = _lines(body[span[0] : span[1]])
    skip = fenced_lines(lines)
    return [ln for i, ln in enumerate(lines) if i not in skip]


def _tables(body: str, heading: str) -> list[list[str]] | None:
    """Every table of the section under *heading* (subsections included), each as its
    header, delimiter and body rows, with or without leading pipes; ``[]`` when the section
    holds none, ``None`` when there is no such section. A table is found by its delimiter
    row (``|---|---|``), so a prose line with a ``|`` in it is never read as a row.

    >>> b = "## E\\n\\n| k | v |\\n|---|---|\\n| a | 1 |\\n\\n### F\\n\\nk | v\\n--|--\\nb | 2\\n"
    >>> [t[2] for t in _tables(b, "E")]
    ['| a | 1 |', 'b | 2']
    """
    lines = _section_lines(body, heading)
    if lines is None:
        return None
    tables, i = [], 1
    while i < len(lines):
        line = lines[i]
        if "|" in line and _is_rule_row(_cells(line)) and "|" in lines[i - 1]:
            rows = [lines[i - 1], line]
            i += 1
            while i < len(lines) and "|" in lines[i] and lines[i].strip():
                rows.append(lines[i])
                i += 1
            tables.append(rows)
        i += 1
    return tables


def extension_points(
    body: str, *, heading: str = EXTENSION_HEADING
) -> dict[str, dict[str, Any]]:
    """The base's declared extension points: ``{key: {"default", "meaning", "row"}}``.

    >>> b = "## Extension points\\n\\n| key | default | meaning |\\n|---|---|---|\\n| `wk` | Mo | week start |\\n"
    >>> extension_points(b)["wk"]["default"]
    'Mo'
    """
    out = {}
    for line in (row for t in _tables(body, heading) or [] for row in t[2:]):
        cells = _cells(line)
        if len(cells) < 2:
            continue
        out[cells[0].strip("`")] = {
            "default": cells[1],
            "meaning": cells[2] if len(cells) > 2 else "",
            "row": line,
        }
    return out


def convention_problems(body: str, *, heading: str = EXTENSION_HEADING) -> list[str]:
    """What breaks the conventions a layer addresses a core by, in a skill that is one: a
    skill whose ``## Extension points`` section holds a table. There, a rule ID must open
    one line only, and the table must have the ``key | default | meaning`` shape. A
    ``|`` row in that section outside any table is named. Any other skill is not checked.

    >>> ext = "## Extension points\\n\\n| key | default | meaning |\\n|---|---|---|\\n"
    >>> convention_problems(ext + "| `wk` | Mo | week |\\n\\n- **TR-1** a\\n- **TR-1** b\\n")
    ['rule ID TR-1 opens 2 lines: a layer addresses a rule by a unique ID']
    >>> convention_problems("## Extension points\\n\\n| key | value |\\n|---|---|\\n| `a` | b |\\n")[0]
    "the Extension points table's header is ['key', 'value'], not key | default | meaning"
    >>> convention_problems("1. **COVID-19** a\\n2. **COVID-19** b\\n")
    []
    """
    tables = _tables(body, heading)
    if tables is None:
        return []
    in_tables = {ln for t in tables for ln in t}
    stray = [
        ln
        for ln in _section_lines(body, heading) or []
        if ln.lstrip().startswith("|") and ln not in in_tables
    ]
    stray_problem = (
        [
            f"the {heading} line {stray[0].strip()!r} looks like a table row but is in no "
            "table (a header and a |---| delimiter row, with no blank line between rows)"
        ]
        if stray
        else []
    )
    if not tables:
        return stray_problem
    seen: dict[str, int] = {}
    for rid in rule_ids(body):
        seen[rid] = seen.get(rid, 0) + 1
    problems = [
        f"rule ID {rid} opens {n} lines: a layer addresses a rule by a unique ID"
        for rid, n in seen.items()
        if n > 1
    ]
    for rows in tables:
        header = [c.lower() for c in _cells(rows[0])]
        if tuple(header) != EXTENSION_COLUMNS:
            problems.append(
                f"the {heading} table's header is {header}, "
                f"not {' | '.join(EXTENSION_COLUMNS)}"
            )
    problems += stray_problem
    keys: set[str] = set()
    for line in (row for t in tables for row in t[2:]):
        cells = _cells(line)
        if len(cells) != len(EXTENSION_COLUMNS):
            problems.append(
                f"the {heading} row {line.strip()!r} has {len(cells)} cells, "
                f"not {len(EXTENSION_COLUMNS)}"
            )
            continue
        if not re.fullmatch(r"`[^`\s]+`", cells[0]):
            problems.append(
                f"the {heading} key {cells[0]!r} is not one word in backticks"
            )
        key = cells[0].strip("`")
        if key in keys:
            problems.append(f"the {heading} key {key!r} is declared twice")
        keys.add(key)
    return problems


# --------------------------------------------------------------------------- lint


def active(overlay: Mapping) -> list[dict]:
    """The overlay's items with status ``active`` (the default)."""
    return [
        i for i in overlay.get("items") or [] if i.get("status", "active") == "active"
    ]


def _tool_set(value: Any) -> set[str]:
    items = value.split(",") if isinstance(value, str) else (value or [])
    return {str(t).strip() for t in items if str(t).strip()}


def widens(field: str, base_value: Any, new_value: Any) -> bool:
    """Whether changing *field* from *base_value* to *new_value* lets the result do more:
    a list of tools (comma-separated or a list) widens when it gains one; any other field
    whenever it changes."""
    if field in TOOL_LIST_FIELDS:
        return bool(_tool_set(new_value) - _tool_set(base_value))
    return new_value != base_value


def _limits(limits: Mapping | None) -> dict:
    return {"max_active_items": None, "widening_fields": (), **(limits or {})}


def finding(level: str, code: str, item: str | None, message: str) -> Finding:
    """One problem, as :func:`lint` reports it unless its host says otherwise."""
    return {"level": level, "code": code, "item": item, "message": message}


def lint(
    overlay: Mapping,
    base_body: str,
    *,
    base_meta: Mapping | None = None,
    limits: Mapping | None = None,
    widens: Callable[[str, Any, Any], bool] = widens,
    extension_heading: str = EXTENSION_HEADING,
    finding: Callable[[str, str, str | None, str], Any] = finding,
) -> list[Finding]:
    """Problems of an overlay against its base: each ``{level, code, item, message}``.

    ``error`` stops a render (an unknown key, a missing target, no reason); ``warning``
    does not (an anchor by quote instead of by rule ID, a mechanic not sent upstream, more
    active items than ``limits["max_active_items"]``, a widening frontmatter change with
    no ``approved_by``).

    ``finding(level, code, item, message)`` makes each problem: a host gives its own to
    change a level or a code, to return its own type, or to leave a problem out (``None``).

    >>> strict = lambda level, code, item, message: (
    ...     None if code == "quote-anchor" else f"{code}: {item}")
    >>> item = {"id": "A-1", "kind": "remove", "anchor": {"quote": "x"}, "reason": "r"}
    >>> lint({"items": [item]}, "- x\\n", finding=strict)
    ['no-origin: A-1']
    """
    out: list[Finding] = []
    limits = _limits(limits)

    def add(level, code, item, message):
        if (made := finding(level, code, item, message)) is not None:
            out.append(made)

    points = extension_points(base_body, heading=extension_heading)
    for key in overlay.get("set") or {}:
        if key not in points:
            add("error", "unknown-extension-point", key,
                f"the core declares no extension point {key!r}; "
                f"declared: {sorted(points) or 'none'}")  # fmt: skip
    seen: set[str] = set()
    targets: dict[tuple, str] = {}
    for item in overlay.get("items") or []:
        no_id = item.get("id") in (None, "")
        bad_id = not no_id and not isinstance(item["id"], (str, int))
        bad_id = bad_id or isinstance(item.get("id"), bool)
        iid = "?" if no_id else str(item["id"]) if bad_id else item["id"]
        kind = item.get("kind")
        written = kind == "add" and item.get("status", "active") == "active"
        if no_id:
            add("error" if written else "warning", "no-id", iid,
                "every item has an id: an added one is written with it")  # fmt: skip
        elif bad_id:
            add("error", "bad-id", iid,
                "an id is a word: quote it (YAML reads an unquoted no, yes, on and off as "
                "true or false, 1.2 as a number, 2026-10-01 as a date)")  # fmt: skip
        elif iid in seen:
            add("error", "duplicate-id", iid, "two items share this id")
        seen.add(iid)
        if kind not in ITEM_KINDS:
            add("error", "bad-kind", iid, f"kind must be one of {ITEM_KINDS}")
        if item.get("status", "active") not in ITEM_STATUSES:
            add("error", "bad-status", iid, f"status must be one of {ITEM_STATUSES}")
        if item.get("class", "instance") not in ITEM_CLASSES:
            add("error", "bad-class", iid, f"class must be one of {ITEM_CLASSES}")
        if not item.get("reason"):
            add("error", "no-reason", iid, "every item says why (reason)")
        if not item.get("origin"):
            add("warning", "no-origin", iid,
                "say where the item came from (origin: an issue, a correction)")  # fmt: skip
        if kind in ("add", "override") and not _written(item, "text").strip():
            add("error", "no-text", iid, f"a {kind} item needs text")
        if item.get("status", "active") != "active":
            continue
        if kind in ("override", "remove"):
            _lint_target(item, iid, base_body, points, targets, add=add)
        if item.get("class") == "mechanic" and item.get("forwarded") in (None, "no"):
            add("warning", "not-forwarded", iid,
                "a mechanic (useful to every user of the core) belongs upstream: "
                "open an issue on the core and record its URL in `forwarded`")  # fmt: skip
    budget = limits["max_active_items"]
    if budget is not None and len(active(overlay)) > budget:
        add("warning", "overlay-budget", "items",
            f"{len(active(overlay))} active items (budget {budget}); "
            "consolidate them, or send mechanics upstream")  # fmt: skip
    _lint_frontmatter(overlay, base_meta or {}, limits, widens, add=add)
    return out


def _lint_target(item, iid, base_body, points, targets, *, add) -> None:
    """What an active override or removal acts on: there, once, and by a rule ID."""
    kind, rule = item["kind"], _written(item, "rule")
    found = None
    if not rule and item.get("rule") not in (None, "") or not (rule or _quote(item)):
        add("error", "no-target", iid,
            f"a {kind} item needs a rule ID (text) or an anchor (anchor: {{quote: ...}})")  # fmt: skip
        return
    if rule and len(_rule_lines(base_body, rule)) > 1:
        add("error", "rule-id-twice", iid,
            f"the core has {rule} more than once: it must be unique")  # fmt: skip
    elif (found := locate(base_body, item)) is None:
        add("error", "target-missing", iid,
            f"target not found in the core: {rule or item['anchor']}; "
            "the core changed: re-anchor or retire this item")  # fmt: skip
    key = (rule, str(item.get("anchor")))
    if key in targets:
        add("error", "target-twice", iid, f"{targets[key]} acts on it too")
    targets[key] = iid
    if found is None:
        return
    if not rule:
        add("warning", "quote-anchor", iid,
            "anchored by quote, not rule ID: fragile when the core is reworded; "
            "ask the core for a rule ID or an extension point")  # fmt: skip
    start, end = found
    if kind == "override" and any(f"`{k}`" in base_body[start:end] for k in points):
        add("warning", "override-of-extension", iid,
            f"{rule or 'this passage'} uses an extension point: "
            "set the value instead of overriding the rule")  # fmt: skip


def _lint_frontmatter(overlay, base_meta, limits, widens, *, add) -> None:
    for field, change in (overlay.get("frontmatter") or {}).items():
        at = f"frontmatter.{field}"
        if not isinstance(change, Mapping) or "value" not in change:
            needed = ", ".join(FRONTMATTER_KEYS)
            add("error", "frontmatter-shape", at, f"{at} needs {needed}")
            continue
        if not change.get("reason"):
            add("error", "no-reason", at, "every frontmatter change says why (reason)")
        if _held(field, change, base_meta, limits, widens):
            add("warning", "needs-approval", at,
                f"{at} widens what the result may do; not applied "
                "until it carries `approved_by`")  # fmt: skip


def _held(field, change, base_meta, limits, widens) -> bool:
    return (
        field in set(limits["widening_fields"])
        and widens(field, base_meta.get(field), change["value"])
        and not change.get("approved_by")
    )


# --------------------------------------------------------------------------- apply


def bold_id_item(item: Mapping) -> str:
    """An added item as a list line opening with its bold id (unless its text already does).

    >>> bold_id_item({"id": "A-1", "text": "Weeks start on Saturday."})
    '- **A-1** Weeks start on Saturday.'
    """
    text, prefix = item["text"].strip(), f"**{item['id']}**"
    return f"- {text}" if text.startswith(prefix) else f"- {prefix} {text}"


def set_values(
    body: str,
    values: Mapping,
    *,
    set_by: str = "this layer",
    heading: str = EXTENSION_HEADING,
) -> str:
    """*body* with the extension points' values set in their table rows: each row's own
    line in the section, outside fenced code blocks (never an example of it), with only its
    second cell replaced and every other byte of the row kept, between single outer pipes."""
    points = extension_points(body, heading=heading)
    cells = {
        points[key]["row"]: (
            f" {value} *(set by {set_by}; core default: {points[key]['default']})* "
        )
        for key, value in values.items()
        if key in points
    }
    span = section_span(body, heading)
    if not cells or span is None:
        return body
    lines = _lines(body[span[0] : span[1]], keepends=True)
    texts = [ln.rstrip("\r\n") for ln in lines]
    skip = fenced_lines(texts)
    out = []
    for i, (line, text) in enumerate(zip(lines, texts)):
        if i not in skip and text in cells:
            line = _with_cell(text, cells.pop(text)) + line[len(text) :]
        out.append(line)
    return body[: span[0]] + "".join(out) + body[span[1] :]


def _with_cell(row: str, cell: str) -> str:
    """*row* with its second cell replaced by *cell*, between single outer pipes."""
    inner = row.strip().strip("|")
    pipes = [m.start() for m in re.finditer(r"(?<!\\)\|", inner)]
    if not pipes:
        return row
    end = pipes[1] if len(pipes) > 1 else len(inner)
    return "|" + inner[: pipes[0] + 1] + cell + inner[end:] + "|"


def drop_empty_bullets(body: str) -> str:
    """*body* without the lines that hold only a bullet or a full stop, as removing the
    words of a whole list item leaves them (a line inside a code fence is kept).

    >>> drop_empty_bullets("- a\\n- \\n- .\\n- b\\n")
    '- a\\n- b\\n'
    """
    lines = _lines(body, keepends=True)
    skip = fenced_lines([ln.rstrip("\r\n") for ln in lines])
    left = {"-", "*", "+", ".", "- .", "* .", "+ ."}
    return "".join(
        ln for i, ln in enumerate(lines) if i in skip or ln.strip() not in left
    )


def apply(
    base_body: str,
    overlay: Mapping,
    *,
    additions_heading: str | None = None,
    item_format: Callable[[Mapping], str] = bold_id_item,
    set_by: str | None = None,
    extension_heading: str = EXTENSION_HEADING,
    verbatim: bool = False,
    tidy: Callable[[str], str] | None = None,
) -> str:
    """The base body with the overlay's values set and its active items applied; added items
    go, one line each (*item_format*), under ``## additions_heading`` at the end (default:
    the overlay's ``additions_heading``, else ``Added by <its name>``).

    An override's text takes the place of its target with the target's line end and list
    marker; ``verbatim`` puts it in exactly as written. ``tidy`` is given the body after
    each removal (:func:`drop_empty_bullets`; by default nothing more is done).

    >>> base = "- One.\\n- Two.\\n"
    >>> two = {"id": "A-1", "kind": "remove", "anchor": {"quote": "Two."}}
    >>> apply(base, {"items": [two]}), apply(base, {"items": [two]}, tidy=drop_empty_bullets)
    ('- One.\\n- \\n', '- One.\\n')
    """
    name = overlay.get("name", "this layer")
    body = set_values(
        base_body,
        overlay.get("set") or {},
        set_by=set_by or name,
        heading=extension_heading,
    )
    adds = []
    for item in active(overlay):
        kind = item.get("kind")
        if kind == "add":
            adds.append(item_format(item))
            continue
        span = locate(body, item)
        if span is None:
            continue  # lint reports it; a host refuses to render before this
        if kind == "override" and verbatim:
            body = body[: span[0]] + (item.get("text") or "") + body[span[1] :]
            continue
        new = (item.get("text") or "").rstrip("\r\n") if kind == "override" else ""
        old = body[span[0] : span[1]]
        if new:
            new += old[len(old.rstrip("\r\n")) :]
        marked = _MARKED.match(new.lstrip("\r\n"))
        if kind == "override" and item.get("rule") and not marked:
            marker = _MARKED.match(old)
            new = (marker[0] if marker else "") + new
        body = body[: span[0]] + new + body[span[1] :]
        if tidy and kind == "remove":
            body = tidy(body)
    body = body.rstrip("\n") + "\n"
    if adds:
        heading = (
            additions_heading or overlay.get("additions_heading") or f"Added by {name}"
        )
        body += f"\n## {heading}\n\n" + "\n".join(adds) + "\n"
    return body


def apply_frontmatter(
    base_meta: Mapping,
    overlay: Mapping,
    *,
    limits: Mapping | None = None,
    widens: Callable[[str, Any, Any], bool] = widens,
) -> dict:
    """*base_meta* with the overlay's ``frontmatter`` changes applied, except a change that
    widens one of ``limits["widening_fields"]`` without ``approved_by`` (the lint says so).

    >>> apply_frontmatter({"tools": "Read"}, {"frontmatter": {"tools": {"value": "Read, Bash"}}},
    ...                   limits={"widening_fields": ["tools"]})
    {'tools': 'Read'}
    """
    meta, limits = dict(base_meta), _limits(limits)
    for field, change in (overlay.get("frontmatter") or {}).items():
        if not isinstance(change, Mapping) or "value" not in change:
            continue
        if not _held(field, change, base_meta, limits, widens):
            meta[field] = change["value"]
    return meta


# --------------------------------------------------------------------------- stamp


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


#: A version a host may write after its name in the marker (``0.1.2``, ``2``, ``0+local``,
#: ``2rc1``, ``1!2.0``).
_VERSION = r" v?(?:\d+!)?\d+(?:(?:a|b|rc)\d+)?(?:\.\d[^\s;]*|\+[^\s;]+)?"


def mark_pattern(marker: str) -> re.Pattern:
    """The GENERATED line a host with *marker* writes, as an HTML comment or a ``#`` one,
    whatever version stands after its name: a file stamped by ``mytool 0.1`` is still its own
    after an upgrade. So a host's name must not itself end in a number standing alone, or in a version ("3b1"). The
    digest is group 1 or group 2.

    >>> bool(mark_pattern("mytool 0.2").search(stamp("a: 1\\n", marker="mytool 0.1", source="x")))
    True
    """
    name = re.escape(re.sub(rf"{_VERSION}$", "", marker))
    line = rf"GENERATED by {name}(?:{_VERSION})?; sha256=([0-9a-f]{{64}})\. [^\n]*"
    return re.compile(rf"<!-- {line}-->|^# {line}", re.MULTILINE)


def _front_matter_end(content: str) -> int:
    if content.startswith("---\n"):
        end = content.find("\n---\n", 4)
        if end >= 0:
            return end + len("\n---\n")
    return 0


def stamp(
    content: str,
    *,
    marker: str,
    source: str,
    comment: tuple[str, str] = HTML_COMMENT,
) -> str:
    """*content* with the GENERATED line after its frontmatter: the digest of *content*,
    and *source* (what to change instead of this file), in *comment*
    (:data:`HASH_COMMENT` for a YAML or TOML file; the stamp is read back in these two
    forms only)."""
    if tuple(comment) not in (HTML_COMMENT, HASH_COMMENT):
        raise ValueError(f"comment must be HTML_COMMENT or HASH_COMMENT, not {comment}")
    opens, closes = comment
    line = (
        f"{opens} GENERATED by {marker}; sha256={sha256_text(content)}. "
        f"Do not edit: {source}{closes}"
    )
    end = _front_matter_end(content)
    return content[:end] + line + "\n" + content[end:]


def unstamp(text: str, *, marker: str) -> tuple[str | None, str]:
    """``(stored digest, text without the GENERATED line)``; ``(None, text)`` unstamped."""
    m = mark_pattern(marker).search(text)
    if not m:
        return None, text
    start, end = m.span()
    end += 1 if text[end : end + 1] == "\n" else 0
    return m.group(1) or m.group(2), text[:start] + text[end:]


def file_status(path: str | Path, *, marker: str) -> str:
    """``missing``, ``generated`` (digest matches), ``hand-edited`` or ``foreign`` (no stamp)."""
    path = Path(path)
    if not path.exists():
        return "missing"
    stored, rest = unstamp(path.read_text(encoding="utf-8"), marker=marker)
    if stored is None:
        return "foreign"
    return "generated" if sha256_text(rest) == stored else "hand-edited"


def errors(findings: Iterable[Finding]) -> list[Finding]:
    """The findings that stop a render."""
    return [f for f in findings if f["level"] == "error"]
