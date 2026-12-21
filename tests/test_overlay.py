"""The host-agnostic overlay engine (skill.overlay): the parts a second host passes in."""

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


def test_validate_checks_the_conventions_a_layer_relies_on(tmp_path):
    good = BASE + "\n## Extension points\n\n| key | default | meaning |\n|---|---|---|\n| `wk` | Mo | week start |\n"
    assert validate(_skill(tmp_path / "a", good)) == []
    twice = BASE + "- **TR-1** Again.\n"
    assert any("TR-1 opens 2 lines" in i for i in validate(_skill(tmp_path / "b", twice)))
    table = "## Extension points\n\n| key | value |\n|---|---|\n| wk | Mo |\n"
    issues = validate(_skill(tmp_path / "c", table))
    assert any("header" in i for i in issues) and any("2 cells" in i for i in issues)


def test_a_skill_without_rules_or_extension_points_is_not_checked(tmp_path):
    assert validate(_skill(tmp_path / "a", "Plain body with **bold** words.\n")) == []
