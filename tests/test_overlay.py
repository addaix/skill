"""The host-agnostic overlay engine (skill.overlay): the parts a second host passes in."""

from datetime import date

import pytest

from skill import overlay as ov
from skill.create import validate

BASE = """## Rules

- **TR-1** Trips are half-open intervals.
- **TR-2** Never guess a year silently.
"""


def _item(iid, kind="add", **kw):
    return {"id": iid, "kind": kind, "reason": "r", "origin": "o", **kw}


def test_a_host_formats_its_own_additions():
    overlay = {"items": [_item("R-1", text="Ask before a deploy.")]}
    body = ov.apply(
        BASE,
        overlay,
        additions_heading="Project additions",
        item_format=lambda i: f"- [{i['id']}] {i['text']}",
    )
    assert body.endswith("## Project additions\n\n- [R-1] Ask before a deploy.\n")


def test_the_budget_of_active_items_is_a_warning():
    overlay = {"items": [_item(f"R-{n}", text="x") for n in range(3)]}
    assert not ov.lint(overlay, BASE, limits={"max_active_items": 3})
    (f,) = ov.lint(overlay, BASE, limits={"max_active_items": 2})
    assert (f["level"], f["code"]) == ("warning", "overlay-budget")
    retired = {"items": overlay["items"] + [_item("R-9", text="x", status="retired")]}
    assert not ov.lint(retired, BASE, limits={"max_active_items": 3})


def test_a_widening_frontmatter_change_waits_for_approval():
    meta = {"tools": "Read, Grep", "model": "haiku"}
    limits = {"widening_fields": ["tools"]}
    wider = {"frontmatter": {"tools": {"value": "Read, Grep, Bash", "reason": "r"}}}
    narrower = {"frontmatter": {"tools": {"value": "Read", "reason": "r"}}}
    approved = {"frontmatter": {"tools": {**wider["frontmatter"]["tools"], "approved_by": "owner"}}}
    assert [f["code"] for f in ov.lint(wider, BASE, base_meta=meta, limits=limits)] == ["needs-approval"]
    assert ov.apply_frontmatter(meta, wider, limits=limits) == meta
    assert ov.apply_frontmatter(meta, narrower, limits=limits)["tools"] == "Read"
    assert ov.apply_frontmatter(meta, approved, limits=limits)["tools"] == "Read, Grep, Bash"
    # a field not listed as widening changes freely
    model = {"frontmatter": {"model": {"value": "opus", "reason": "r"}}}
    assert ov.apply_frontmatter(meta, model, limits=limits)["model"] == "opus"


def test_a_frontmatter_change_needs_a_value_and_a_reason():
    bad = {"frontmatter": {"tools": "Read", "model": {"value": "opus"}}}
    codes = sorted(f["code"] for f in ov.lint(bad, BASE))
    assert codes == ["frontmatter-shape", "no-reason"]


def test_each_host_recognises_only_its_own_stamp(tmp_path):
    text = "---\nname: x\n---\nbody\n"
    stamped = ov.stamp(text, marker="role renderer", source="change the overlay.")
    path = tmp_path / "agent.md"
    path.write_text(stamped)
    assert ov.file_status(path, marker="role renderer") == "generated"
    assert ov.file_status(path, marker="skill layer") == "foreign"
    path.write_text(stamped.replace("body", "edited"))
    assert ov.file_status(path, marker="role renderer") == "hand-edited"
    assert ov.unstamp(stamped, marker="role renderer")[1] == text


def test_the_layer_adapter_renders_what_the_engine_applies():
    from skill import layer

    overlay = {"name": "acme", "items": [_item("A-1", "remove", rule="TR-2")]}
    assert layer.apply_overlay(BASE, overlay) == ov.apply(BASE, overlay)
    assert layer.lint(overlay, BASE) == ov.lint(overlay, BASE)


def _skill(tmp_path, body):
    d = tmp_path / "s"
    d.mkdir(parents=True)
    (d / "SKILL.md").write_text(f"---\nname: s\ndescription: A test skill.\n---\n{body}")
    return str(d)


EXT = "\n## Extension points\n\n| key | default | meaning |\n|---|---|---|\n| `wk` | Mo | week start |\n"


def test_validate_checks_the_conventions_a_layer_core_relies_on(tmp_path):
    assert validate(_skill(tmp_path / "a", BASE + EXT)) == []
    twice = BASE + "- **TR-1** Again.\n" + EXT
    assert any("TR-1 opens 2 lines" in i for i in validate(_skill(tmp_path / "b", twice)))
    table = "## Extension points\n\n| key | value |\n|---|---|\n| wk | Mo |\n"
    issues = validate(_skill(tmp_path / "c", table))
    assert any("header" in i for i in issues) and any("2 cells" in i for i in issues)


def test_a_skill_that_is_no_layer_core_is_not_checked(tmp_path):
    plain = "Plain body with **bold** words.\n1. **COVID-19** a\n2. **COVID-19** b\n"
    assert validate(_skill(tmp_path / "a", plain)) == []
    listed = "## Extension points\n\n- add a backend\n- add a profile\n"
    assert validate(_skill(tmp_path / "b", listed)) == []


def test_a_rule_shown_in_a_fenced_example_is_no_second_rule(tmp_path):
    body = BASE + "\n```markdown\n- **TR-1** as a layer would write it\n```\n" + EXT
    assert validate(_skill(tmp_path / "a", body)) == []


def test_a_table_without_leading_pipes_is_read():
    core = "## Extension points\n\nkey | default | meaning\n---|---|---\n`wk` | Mo | week start\n"
    assert ov.extension_points(core)["wk"]["default"] == "Mo"
    assert ov.lint({"set": {"wk": "Sa"}}, core) == []
    assert ov.convention_problems(core) == []
    prose = "## Extension points\n\nChoose a | b as you like.\n"
    assert ov.extension_points(prose) == {}


def test_the_layer_host_refuses_a_frontmatter_block():
    from skill import layer

    overlay = {"name": "acme", "frontmatter": {"model": {"value": "opus", "reason": "r"}}}
    assert [f["code"] for f in layer.lint(overlay, BASE)] == ["frontmatter-unsupported"]


def test_every_table_of_the_section_is_read():
    core = (
        "## Extension points\n\n### Dates\n\n| key | default | meaning |\n|---|---|---|\n"
        "| `wk` | Mo | week start |\n\n### Places\n\n| key | default | meaning |\n"
        "|:---|:---:|---:|\n| `tz` | UTC | time zone |\n"
    )
    assert set(ov.extension_points(core)) == {"wk", "tz"}
    assert ov.lint({"set": {"tz": "CET"}}, core) == []
    assert ov.convention_problems(core) == []


def test_a_fenced_example_table_is_not_the_table():
    core = (
        "## Extension points\n\n```markdown\n| key | default | meaning |\n|---|---|---|\n"
        "| `ex` | 1 | example |\n```\n\n| key | default | meaning |\n|---|---|---|\n"
        "| `wk` | Mo | week start |\n"
    )
    assert set(ov.extension_points(core)) == {"wk"}


def test_an_escaped_pipe_is_inside_its_cell_and_a_lone_backtick_swallows_nothing():
    core = (
        "## Extension points\n\n| key | default | meaning |\n|---|---|---|\n"
        "| `sep` | `a\\|b` | one of a \\| b |\n| `root` | `C:\\` | the root dir |\n"
        "| `wk` | `Mo | week start |\n"
    )
    assert ov.convention_problems(core) == []
    points = ov.extension_points(core)
    assert points["sep"]["default"] == "`a\\|b`"
    assert points["root"]["default"] == "`C:\\`" and points["wk"]["meaning"] == "week start"
    out = ov.apply(core, {"name": "n", "set": {"sep": "X", "root": "D:"}})
    assert "| `sep` | X *(set by n; core default: `a\\|b`)* | one of a \\| b |" in out
    assert "| `root` | D: *(set by n; core default: `C:\\`)* | the root dir |" in out


def test_rows_without_a_table_are_named():
    core = (
        "## Extension points\n\n| key | default | meaning |\n|---|---|---|\n"
        "| `wk` | Mo | week start |\n\n| `tz` | UTC | time zone |\n"
    )
    assert any("in no table" in p for p in ov.convention_problems(core))


@pytest.mark.parametrize(
    "fence",
    [
        "````\n```\n- **TR-1** x\n```\n````\n",
        "~~~\n- **TR-1** x\n~~~\n",
    ],
)
def test_rule_ids_skip_every_fence_shape(fence):
    assert ov.rule_ids(fence + "- **TR-1** the rule\n") in (["TR-1"], [])
    assert ov.rule_ids("- **TR-1** the rule\n" + fence) == ["TR-1"]



def test_a_fence_opened_on_a_list_item_or_nested_is_a_fence():
    core = (
        "## Extension points\n\n- an example:\n  ```md\n  | x | y |\n  ```\n\n"
        "| key | default | meaning |\n|---|---|---|\n| `wk` | Mo | week start |\n"
    )
    assert set(ov.extension_points(core)) == {"wk"}
    nested = "- a\n  10. b\n       ```\n       - **TR-1** example\n       ```\n- **TR-1** rule\n"
    assert ov.rule_ids(nested) == ["TR-1"]


def test_rows_with_no_table_at_all_are_named():
    core = "## Extension points\n\n| key | default | meaning |\n| `wk` | Mo | week start |\n"
    assert any("in no table" in p for p in ov.convention_problems(core))



def test_a_fence_that_never_closes_outside_commonmark_hides_nothing():
    core = (
        "## Extension points\n\nExample:\n\n    ```python\n\n"
        "| key | default | meaning |\n|---|---|---|\n| `wk` | Mo | week start |\n"
    )
    assert set(ov.extension_points(core)) == {"wk"}
    diff = (
        "## Extension points\n\n```diff\n+ ```\n```\n\n"
        "| key | default | meaning |\n|---|---|---|\n| `wk` | Mo | week start |\n"
    )
    assert set(ov.extension_points(diff)) == {"wk"}


def test_setting_a_value_keeps_the_rest_of_the_row_and_skips_examples():
    row = "| `wk` | Mo | a or \\|"
    core = (
        "## Extension points\n\n```md\n| key | default | meaning |\n|---|---|---|\n"
        + row + "\n```\n\n| key | default | meaning |\n|---|---|---|\n" + row + "\n"
    )
    out = ov.apply(core, {"name": "n", "set": {"wk": "Sa"}})
    assert out.count(row) == 1  # the example's row is untouched
    assert "| `wk` | Sa *(set by n; core default: Mo)* | a or \\|\n" in out



def test_a_fence_that_never_closes_hides_nothing():
    core = (
        "## Extension points\n\n- item\n  ~~~~~~\n\n"
        "| key | default | meaning |\n|---|---|---|\n| `wk` | Mo | week start |\n"
    )
    assert set(ov.extension_points(core)) == {"wk"}


def test_a_two_cell_row_is_set():
    core = "## Extension points\n\n| key | default |\n|---|---|\n| `wk` | Mo |\n"
    out = ov.apply(core, {"name": "n", "set": {"wk": "Sa"}})
    assert "| `wk` | Sa *(set by n; core default: Mo)* |\n" in out



@pytest.mark.parametrize(
    "stray",
    ["- ``` opens a fence\n", "    ```python\n", "> ```md\n> | x |\n"],
)
def test_a_stray_opener_never_hides_the_table_before_a_real_fence(stray):
    core = (
        "## Extension points\n\n" + stray + "\n| key | default | meaning |\n|---|---|---|\n"
        "| `wk` | Mo | week start |\n\n```yaml\nset: {wk: Sa}\n```\n"
    )
    assert set(ov.extension_points(core)) == {"wk"}
    assert "Sa *(set by n" in ov.apply(core, {"name": "n", "set": {"wk": "Sa"}})


TABLE = "| key | default | meaning |\n|---|---|---|\n| `wk` | Mo | week start |\n"


@pytest.mark.parametrize(
    "before, after",
    [
        # a tab is four columns: these openers are indented code or a list item's, not
        # margin fences that reach the example below the table
        ("\t```py\n", "\n```yaml\nset: 1\n```\n"),
        ("-\t```md\n", "\n```yaml\nset: 1\n```\n"),
        # a fence line four columns past the opener is a line of the code
        ("```md\nx\n    ```\n```\n", ""),
        ("~~~\nx\n\t~~~\n~~~\n", ""),
    ],
)
def test_a_fence_is_read_by_its_columns(before, after):
    core = f"## Extension points\n\n{before}\n{TABLE}{after}"
    assert set(ov.extension_points(core)) == {"wk"}


def test_a_fence_in_a_list_item_closes_a_little_deeper_than_it_opened():
    lines = ["1. x", "   ```py", "   code", "    ```", "y"]
    assert sorted(ov.fenced_lines(lines)) == [1, 2, 3]


@pytest.mark.parametrize(
    "line", ["```py", "    ```py", "> ```py", "```py\n~~~x", "```py\n        ```"]
)
def test_openers_that_never_close_are_read_in_linear_time(line):
    import time

    lines = (line + "\n").splitlines() * (60_000 // len(line.split("\n")))
    start = time.perf_counter()
    assert ov.fenced_lines(lines) == set()
    assert time.perf_counter() - start < 10  # it took minutes when each one scanned on


@pytest.mark.parametrize("end", ["\n", "\r\n", "\r"])
def test_every_line_end_reads_and_sets_the_same_keys(end):
    core = f"# A\n\n## Extension points\n\n{TABLE}\n## B\n".replace("\n", end)
    assert set(ov.extension_points(core)) == {"wk"}
    out = ov.set_values(core, {"wk": "Sa"}, set_by="n")
    assert out == core.replace(" Mo ", " Sa *(set by n; core default: Mo)* ")


def test_a_row_ending_in_a_form_feed_is_set():
    core = "## Extension points\n\n| key | default | meaning |\n|---|---|---|\n| `wk` | Mo | w |\x0c\n| `tz` | UTC | z |\n"
    out = ov.apply(core, {"name": "n", "set": {"wk": "Sa", "tz": "CET"}})
    assert "Sa *(set by n" in out and "CET *(set by n" in out


LISTED = "## Rules\n\n- Cite the page.\n- Never guess.\n- Say so.\n"


def _quoting(id_, kind, quote=None, **fields):
    anchor = {"anchor": {"quote": quote}} if quote else {}
    return {"id": id_, "kind": kind, "reason": "r", "origin": "o", **anchor, **fields}


def test_a_host_puts_an_override_in_as_written_and_tidies_after_a_removal():
    items = [
        _quoting("A-1", "override", "- Cite the page.\n", text="- Cite both.\n\n"),
        _quoting("A-2", "remove", "Never guess."),
    ]
    plain = ov.apply(LISTED, {"items": items})
    assert plain == "## Rules\n\n- Cite both.\n- \n- Say so.\n"
    host = ov.apply(
        LISTED, {"items": items}, verbatim=True, tidy=ov.drop_empty_bullets
    )
    assert host == "## Rules\n\n- Cite both.\n\n- Say so.\n"


def test_an_empty_bullet_in_a_code_example_is_kept():
    body = "- a\n- \n\n```yaml\nitems:\n  -\n```\n"
    assert ov.drop_empty_bullets(body) == "- a\n\n```yaml\nitems:\n  -\n```\n"


def test_a_host_makes_its_own_findings():
    def finding(level, code, item, message):
        if code == "quote-anchor":
            return None
        return ("error" if code == "no-origin" else level, f"host-{code}", item)

    item = _quoting("A-1", "remove", "Never guess.", origin=None)
    change = {"frontmatter": {"tools": {"value": "Read"}}}
    found = ov.lint({"items": [item], **change}, LISTED, finding=finding)
    assert found == [
        ("error", "host-no-origin", "A-1"),
        ("error", "host-no-reason", "frontmatter.tools"),
    ]


def test_an_item_without_an_id_is_named_and_breaks_only_what_is_written_with_it():
    items = [_quoting(None, "add", text="x"), _quoting(None, "remove", "Never guess.")]
    levels = [
        f["level"]
        for f in ov.lint({"items": items}, LISTED)
        if f["code"] in ("no-id", "duplicate-id")
    ]
    assert levels == ["error", "warning"]


@pytest.mark.parametrize("comment", [ov.HTML_COMMENT, ov.HASH_COMMENT])
def test_a_stamp_survives_an_upgrade_of_its_host(comment, tmp_path):
    path = tmp_path / "f"
    text = ov.stamp("a: 1\n", marker="tool 0.0.1", source="s", comment=comment)
    assert text.startswith(f"{comment[0]} GENERATED by tool 0.0.1; sha256=")
    path.write_text(text)
    for marker in ("tool", "tool 0.0.2", "tool 1.0.dev3+g1", "tool 0+unknown"):
        assert ov.file_status(path, marker=marker) == "generated"
        assert ov.unstamp(text, marker=marker)[1] == "a: 1\n"
    path.write_text(text + "b: 2\n")
    assert ov.file_status(path, marker="tool") == "hand-edited"
    assert ov.file_status(path, marker="tool extra") == "foreign"
    path.write_text(ov.stamp("a: 1\n", marker="tool extra", source="s"))
    assert ov.file_status(path, marker="tool") == "foreign"


@pytest.mark.parametrize("version", ["2rc1", "1a1", "1!2.0", "2", "1.0b2.dev3", "v1.2"])
def test_a_stamp_of_any_version_survives_an_upgrade(version, tmp_path):
    path = tmp_path / "f"
    path.write_text(ov.stamp("a: 1\n", marker=f"tool {version}", source="s"))
    for marker in ("tool", "tool 3.0", f"tool {version}"):
        assert ov.file_status(path, marker=marker) == "generated"
    for other in ("tool 2 extra", "tool2", "tool 2x"):
        assert ov.file_status(path, marker=other) == "foreign"


def test_a_long_line_of_version_parts_is_read_in_linear_time():
    import time

    line = "<!-- GENERATED by tool 1" + ".1" * 40_000 + "\n"
    start = time.perf_counter()
    assert not ov.mark_pattern("tool").search(line)
    assert time.perf_counter() - start < 1


@pytest.mark.parametrize("anchor", ["Rules", ["Rules"], {"quote": ["Never"]}, {"heading": "Rules"}, 3, {"quote": "Never guess.", "heading": 3}])  # fmt: skip
@pytest.mark.parametrize("kind", ["override", "remove"])
def test_an_anchor_without_a_quote_is_no_target(kind, anchor):
    item = {"id": "A-1", "kind": kind, "anchor": anchor, "text": "x", "reason": "r"}
    assert "no-target" in [f["code"] for f in ov.lint({"items": [item]}, LISTED)]
    assert ov.locate(LISTED, item) is None


@pytest.mark.parametrize("bad", [3, True, ["R-1"], {"quote": "x"}])
@pytest.mark.parametrize("key, code", [("rule", "no-target"), ("text", "no-text")])
def test_a_rule_or_text_that_is_no_text_is_an_error(key, code, bad):
    item = {"id": "A-1", "kind": "override", "rule": "R-1", "text": "x", key: bad}
    assert code in [f["code"] for f in ov.lint({"items": [item]}, LISTED)]


def test_a_rule_that_is_no_text_is_not_passed_over_for_the_anchor():
    item = {**_quoting("A-1", "remove", "Never guess."), "rule": 3}
    assert "no-target" in [f["code"] for f in ov.lint({"items": [item]}, LISTED)]


@pytest.mark.parametrize("bad", [[], {}, ["A-1"], False, True, 1.5, date(2026, 10, 1)])
def test_an_id_that_is_no_word_is_an_error(bad):
    item = {"id": bad, "kind": "add", "text": "x", "reason": "r", "origin": "o"}
    found = ov.lint({"items": [item, item]}, LISTED)
    assert [f["code"] for f in found] == ["bad-id", "bad-id"]
    assert all(f["level"] == "error" for f in found)


def _codes(items, body=LISTED):
    return [f["code"] for f in ov.lint({"items": items}, body)]


def test_an_anchor_of_any_shape_on_an_added_item_is_not_read():
    items = [_quoting("A-1", "add", text="x", anchor="Rules")]
    assert _codes(items) == []
    assert _codes([{**items[0], "kind": "odd"}]) == ["bad-kind"]


@pytest.mark.parametrize("status", ["retired", "proposed"])
def test_an_added_item_that_is_not_active_may_lack_an_id(status):
    item = _quoting(None, "add", text="x", status=status)
    assert [f["level"] for f in ov.lint({"items": [item]}, LISTED)] == ["warning"]
    assert _codes([_quoting(0, "add", text="x")]) == []


def test_the_lint_goes_on_after_a_bad_kind_and_names_a_vanished_target_twice():
    odd = _quoting("A-1", "odd", reason=None)
    assert _codes([odd]) == ["bad-kind", "no-reason"]
    gone = [_quoting(i, "remove", "Not there.") for i in ("A-1", "A-2")]
    assert _codes(gone) == ["target-missing", "target-missing", "target-twice"]


@pytest.mark.parametrize("end", ["\n", "\r\n"])
def test_every_empty_bullet_goes_whatever_the_line_end(end):
    body = end.join(["- a", "* .", "+ .", "+", ".", "```", "  -", "```", "2. ", ""])
    kept = end.join(["- a", "```", "  -", "```", "2. ", ""])
    assert ov.drop_empty_bullets(body) == kept


def test_tidy_runs_after_a_removal_only():
    calls = []
    items = [_quoting("A-1", "override", "Say so.", text="Do."), _quoting("A-2", "add", text="x")]
    ov.apply(LISTED, {"items": items}, tidy=lambda body: calls.append(body) or body)
    assert calls == []


def test_a_name_that_ends_in_a_digit_led_word_is_no_version():
    text = ov.stamp("a\n", marker="render 3d", source="s")
    assert ov.unstamp(text, marker="render 2d") == (None, text)
    assert ov.unstamp(text, marker="render 3d")[1] == "a\n"


def test_a_stamp_is_written_only_as_it_can_be_read():
    with pytest.raises(ValueError, match="HASH_COMMENT"):
        ov.stamp("a\n", marker="tool", source="s", comment=("//", ""))
    quoted = "x " + ov.stamp("a\n", marker="tool", source="s", comment=ov.HASH_COMMENT)
    assert ov.unstamp(quoted, marker="tool") == (None, quoted)


def _override(base, text, rule="DC-2"):
    item = {"id": "A-1", "kind": "override", "rule": rule, "text": text}
    return ov.apply(base, {"items": [item]})


@pytest.mark.parametrize(
    "marker", ["- ", "* ", "+ ", "-   ", "2. ", "12) ", "  - ", "\t* ", ""]
)
@pytest.mark.parametrize("eol", ["\n", "\r\n", "\r"])
def test_an_override_keeps_the_marker_and_the_line_end_of_its_rule(marker, eol):
    base = f"{marker}**DC-1** One.{eol}{marker}**DC-2** Two.{eol}{marker}**DC-3** Three.\n"
    expected = base.replace("Two.", "New two.")
    assert _override(base, "**DC-2** New two.") == expected
    assert _override(base, "**DC-2** New two.\n") == expected
    assert _override(base, "**DC-2** New two.\r\n") == expected


def test_an_override_with_a_marker_of_its_own_keeps_that_one():
    base = "- **DC-1** One.\n- **DC-2** Two.\n"
    for new in ("* **DC-2** New.", "2. **DC-2** New.", "- New.", "\n- New."):
        assert _override(base, new) == f"- **DC-1** One.\n{new}\n"
    assert _override(base, "*New* two.") == "- **DC-1** One.\n- *New* two.\n"


@pytest.mark.parametrize("eol", ["\n", "\r\n", "\r"])
def test_every_listed_rule_has_its_own_span(eol):
    lines = ["# T", "- **TR-1** one", "  more", "1. **TR-2** two", "", "**TR-3** three"]
    lines += ["", "```", "- **TR-4** an example", "```", "- **TR-4** four", "text"]
    body = eol.join(lines) + eol
    spans = {rid: ov.rule_span(body, rid) for rid in ov.rule_ids(body)}
    assert {rid: body[a:b] for rid, (a, b) in spans.items()} == {
        "TR-1": f"- **TR-1** one{eol}  more{eol}",
        "TR-2": f"1. **TR-2** two{eol}",
        "TR-3": f"**TR-3** three{eol}",
        "TR-4": f"- **TR-4** four{eol}text{eol}",
    }
    assert ov.rule_span(body, "TR-9") is None


def test_a_rule_shown_only_in_an_example_is_no_target():
    assert ov.rule_span("```\n- **TR-1** an example\n```\n", "TR-1") is None


@pytest.mark.parametrize("kind", ["override", "remove"])
def test_a_rule_goes_with_its_own_code_block_and_the_next_one_is_found(kind):
    code = "  ```sh\n  # a comment\n\n  - x\n  ```\n"
    base = f"- **TR-1** one\n{code}- **TR-2** two\n\n```\ny\n```\n"
    first = {"id": "A-1", "kind": kind, "rule": "TR-1", "text": "**TR-1** n1"}
    second = {"id": "A-2", "kind": "override", "rule": "TR-2", "text": "**TR-2** n2"}
    out = ov.apply(base, {"items": [first, second]})
    left = "- **TR-1** n1\n" if kind == "override" else ""
    assert out == f"{left}- **TR-2** n2\n\n```\ny\n```\n"


def test_a_rule_shown_in_an_example_is_no_second_one_to_the_lint():
    base = "```\n- **TR-1** an example\n```\n\n- **TR-1** one\n"
    item = {"id": "A-1", "kind": "override", "rule": "TR-1", "text": "**TR-1** new"}
    found = ov.lint({"name": "x", "items": [item]}, base_body=base)
    assert not {"rule-id-twice", "target-missing"} & {f["code"] for f in found}


@pytest.mark.parametrize(
    "after",
    [
        "- ```sh\n  keep me\n  ```\n- **TR-2** two\n",  # an item that opens with a fence
        "1. ```sh\n   keep me\n   ```\n",
        "- **TR-2** two\n  ```sh\n  y\n  ```\n- **TR-3** three\n",
    ],
)
@pytest.mark.parametrize("code", ["", "  ```sh\n  x\n  ```\n", "  ```sh\n  x\n"])
def test_a_rule_never_takes_the_item_after_it(code, after):
    rule = f"- **TR-1** one\n{code}"
    a, b = ov.rule_span(rule + after, "TR-1")
    assert (rule + after)[a:b] == rule


def test_a_code_block_at_the_margin_right_under_a_rule_goes_with_it():
    rule = "- **TR-1** one\n```\n- x\n\n- **TR-9** an example\n```\n"
    a, b = ov.rule_span(rule + "- **TR-2** two\n", "TR-1")
    assert (a, b) == (0, len(rule))


@pytest.mark.parametrize(
    "rule",
    [
        "- **TR-1** one\n  ```sh\n  x\n```\n",  # its fence closed at the margin
        "- **TR-1** one\n  ```sh\n  cat <<E\nx\nE\n  ```\n",
        "**TR-1** one\n  ```sh\nx\n  ```\n",
        "- **TR-1** one\n```md\n- ```sh\n```\n",
        "- **TR-1** one\n```\nc\n```\n  ```sh\n  x\n",  # a second one that never closes
    ],
)
def test_a_rule_goes_with_all_of_its_code_and_no_more(rule):
    mark = "- " if rule.startswith("- ") else ""
    body = f"{rule}{mark}**TR-2** two\n  ```sh\n  y\n  ```\n"
    assert ov.rule_span(body, "TR-1") == (0, len(rule))
    if "TR-2" in ov.rule_ids(body):  # else a fence that never closes hides it from all
        assert ov.rule_span(body, "TR-2") == (len(rule), len(body))
