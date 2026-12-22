"""Layering a specialisation over a core skill: render, check, refuse."""

import json
import os
import shutil
from pathlib import Path

import pytest
import yaml

from skill.base import parse_frontmatter, render_frontmatter
from skill.layer import check, core_fingerprint, file_status, lint, render_skill

CORE = """---
name: dates-core
description: Generic date reasoning.
---

# Dates

## Extension points

| key | default | meaning |
|---|---|---|
| `date-order` | ask | how to read 03/04 |
| `week-start` | Monday | first day of a week |

## Rules

- **DC-1** Trips are half-open intervals.
- **DC-2** Never guess a year silently.
  Say which year you chose.
- **DC-3** Read 03/04 by `date-order`.
"""

OVERLAY = {
    "name": "acme-dates",
    "description": "Date reasoning for Acme trips. Use instead of dates-core here.",
    "core": "../dates-core",
    "set": {"date-order": "day first (DMY)"},
    "items": [
        {
            "id": "ACME-1",
            "kind": "add",
            "text": "A fiscal week starts on Saturday.",
            "reason": "Acme reporting",
            "class": "instance",
            "forwarded": "not-needed",
        },
        {
            "id": "ACME-2",
            "kind": "override",
            "rule": "DC-2",
            "text": "**DC-2** Acme trips without a year are next year's; say so.",
            "reason": "Acme plans ahead",
            "class": "instance",
            "forwarded": "not-needed",
        },
    ],
}


@pytest.fixture
def layout(tmp_path):
    core = tmp_path / "dates-core"
    (core / "references").mkdir(parents=True)
    (core / "SKILL.md").write_text(CORE)
    (core / "references" / "calendars.md").write_text("# Calendars\n")
    spec = tmp_path / "acme-dates"
    spec.mkdir()
    (spec / "overlay.yaml").write_text(yaml.safe_dump(OVERLAY, sort_keys=False))
    return core, spec


def test_render_applies_values_overrides_and_adds(layout):
    core, spec = layout
    r = render_skill(spec)
    assert r["status"] == "rendered", r["findings"]
    text = (spec / "SKILL.md").read_text()
    meta, body = parse_frontmatter(text)
    assert meta["name"] == "acme-dates"
    assert meta["metadata"]["specialises"] == "dates-core"
    assert "day first (DMY) *(set by acme-dates; core default: ask)*" in body
    assert "next year's" in body and "Never guess a year" not in body
    assert "Say which year you chose" not in body  # the continuation line went with it
    assert "- **DC-1** Trips are half-open" in body  # untouched rules stay
    assert "- **ACME-1** A fiscal week" in body
    assert (spec / "references" / "calendars.md").exists()
    assert file_status(spec / "SKILL.md") == "generated"


def test_core_improvement_flows_in_on_rerender(layout):
    core, spec = layout
    render_skill(spec)
    assert check(spec)["status"] == "current"
    (core / "SKILL.md").write_text(
        CORE.replace("- **DC-3**", "- **DC-4** Prefer ISO 8601 in output.\n- **DC-3**")
    )
    c = check(spec)
    assert c["status"] == "stale" and "core" in c["reasons"][0]
    render_skill(spec)
    assert "DC-4" in (spec / "SKILL.md").read_text()
    assert check(spec)["status"] == "current"


def test_overlay_change_makes_it_stale(layout):
    _, spec = layout
    render_skill(spec)
    ov = yaml.safe_load((spec / "overlay.yaml").read_text())
    ov["set"]["week-start"] = "Sunday"
    (spec / "overlay.yaml").write_text(yaml.safe_dump(ov))
    assert check(spec)["status"] == "stale"


def test_vanished_target_breaks_loudly(layout):
    core, spec = layout
    render_skill(spec)
    (core / "SKILL.md").write_text(CORE.replace("**DC-2**", "**DC-9**"))
    c = check(spec)
    assert c["status"] == "broken"
    assert any(f["code"] == "target-missing" for f in c["findings"])
    assert render_skill(spec)["status"] == "refused"


def test_hand_edit_is_refused(layout):
    _, spec = layout
    render_skill(spec)
    p = spec / "SKILL.md"
    p.write_text(p.read_text() + "\nmy edit\n")
    assert check(spec)["status"] == "hand-edited"
    assert render_skill(spec)["status"] == "refused"
    assert render_skill(spec, force=True)["status"] == "rendered"


def test_lint_codes():
    _, body = parse_frontmatter(CORE)
    ov = {
        **OVERLAY,
        "set": {"tz": "UTC"},
        "items": [
            {
                "id": "X",
                "kind": "remove",
                "anchor": {"heading": "Rules", "quote": "half-open"},
                "reason": "r",
            },
            {
                "id": "Y",
                "kind": "override",
                "rule": "DC-3",
                "text": "**DC-3** x",
                "reason": "r",
            },
            {
                "id": "Z",
                "kind": "add",
                "text": "useful to all",
                "reason": "r",
                "class": "mechanic",
            },
            {"id": "Z", "kind": "add", "text": "dup"},
        ],
    }
    codes = {f["code"] for f in lint(ov, body)}
    assert {
        "unknown-extension-point",
        "quote-anchor",
        "override-of-extension",
        "not-forwarded",
        "duplicate-id",
        "no-reason",
    } <= codes


def test_core_by_name_via_search_dirs(layout, tmp_path):
    _, spec = layout
    ov = yaml.safe_load((spec / "overlay.yaml").read_text())
    ov["core"] = "dates-core"
    (spec / "overlay.yaml").write_text(yaml.safe_dump(ov))
    assert render_skill(spec, search_dirs=[tmp_path])["status"] == "rendered"
    with pytest.raises(FileNotFoundError):
        render_skill(spec, search_dirs=[tmp_path / "nowhere"])


def test_cli(layout):
    from skill.__main__ import layer_check, layer_render

    _, spec = layout
    assert "rendered" in layer_render(str(spec))
    assert layer_check(str(spec)).startswith("current")
    (spec / "overlay.yaml").write_text(
        (spec / "overlay.yaml").read_text().replace("DMY", "YMD")
    )
    with pytest.raises(SystemExit) as e:
        layer_check(str(spec), json=True)
    assert e.value.code == 1


def test_bad_status_and_duplicate_rule_id():
    _, body = parse_frontmatter(CORE + "- **DC-2** again\n")
    ov = {
        **OVERLAY,
        "items": [
            {**OVERLAY["items"][1]},
            {"id": "S", "kind": "add", "text": "x", "reason": "r", "status": "retierd"},
        ],
    }
    codes = {f["code"] for f in lint(ov, body)}
    assert {"rule-id-twice", "bad-status"} <= codes


def _as_rendered_before_the_marker(spec, files):
    """Rewrite a render as earlier versions left it: the record in the frontmatter."""
    from skill.layer import LAYER_MARKER, _stamp, _unstamp

    meta, body = parse_frontmatter(_unstamp((spec / "SKILL.md").read_text())[1])
    meta["metadata"] |= {"core-fingerprint": "0" * 16, "core-files": ",".join(files)}
    (spec / "SKILL.md").write_text(_stamp(render_frontmatter(meta) + body))
    (spec / LAYER_MARKER).unlink()


def test_the_marker_records_the_core_and_the_copied_files(layout, tmp_path):
    core, spec = layout
    (core / "references" / "__pycache__").mkdir()
    (core / "references" / "__pycache__" / "x.pyc").write_bytes(b"x")
    render_skill(spec)
    marker = json.loads((spec / ".skill-layer.json").read_text())
    assert marker["core"] == "dates-core"
    assert marker["files"] == ["references/calendars.md"]
    assert marker["fingerprint"] == core_fingerprint(core)
    assert str(tmp_path) not in json.dumps(marker)
    assert set(parse_frontmatter((spec / "SKILL.md").read_text())[0]["metadata"]) <= {
        "specialises",
        "core-commit",
    }


def test_a_layer_rendered_before_the_marker_renders_again_cleanly(layout):
    core, spec = layout
    (core / "references" / "old.md").write_text("old\n")
    render_skill(spec)
    _as_rendered_before_the_marker(
        spec, ["references/calendars.md", "references/old.md"]
    )
    (core / "references" / "old.md").unlink()
    (core / "references" / "calendars.md").write_text("# Calendars, revised\n")
    c = check(spec)
    assert c["status"] == "stale" and "render again" in c["reasons"][0]
    assert render_skill(spec)["status"] == "rendered"
    assert not (spec / "references" / "old.md").exists()
    assert (spec / "references" / "calendars.md").read_text().endswith("revised\n")
    assert "core-files" not in (spec / "SKILL.md").read_text()
    assert check(spec)["status"] == "current"


def test_a_file_list_never_reaches_outside_the_copied_folders(layout):
    _, spec = layout
    render_skill(spec)
    outside = spec.parent / "keep.md"
    outside.write_text("mine\n")
    marker = json.loads((spec / ".skill-layer.json").read_text())
    marker["files"] += ["../keep.md", "references/../overlay.yaml", str(outside)]
    (spec / ".skill-layer.json").write_text(json.dumps(marker))
    render_skill(spec)
    assert outside.exists() and (spec / "overlay.yaml").exists()


def test_install_and_uninstall_leave_a_layer_folder_alone(layout, tmp_path):
    from skill.install import _create_link, _is_install_of

    _, spec = layout
    render_skill(spec)
    source = tmp_path / "store" / "acme-dates"
    shutil.copytree(spec, source)  # the store holds the same skill, byte for byte
    assert not _is_install_of(spec, source, key="acme/acme-dates", name="acme-dates")
    (source / "SKILL.md").write_text("a newer version\n")
    with pytest.raises(FileExistsError):
        _create_link(source, spec, copy=True, key="acme/acme-dates")
    assert (spec / "overlay.yaml").exists()
    # a copy of a layer that install made itself is still its own
    copy = _create_link(source, tmp_path / "host" / "acme-dates", copy=True, key="a/b")
    assert _is_install_of(copy, source, key="a/b")


def test_a_file_list_written_on_windows_names_the_same_files(layout):
    _, spec = layout
    render_skill(spec)
    _as_rendered_before_the_marker(spec, ["references\\calendars.md"])
    render_skill(spec)
    assert (spec / "references" / "calendars.md").exists()


def test_a_lost_marker_is_repaired_with_force(layout):
    core, spec = layout
    render_skill(spec)
    (spec / ".skill-layer.json").unlink()
    (core / "references" / "calendars.md").write_text("# Calendars, revised\n")
    assert "with force" in check(spec)["reasons"][0]
    with pytest.raises(FileExistsError, match="force"):
        render_skill(spec)
    assert render_skill(spec, force=True)["status"] == "rendered"
    assert (spec / "references" / "calendars.md").read_text().endswith("revised\n")
    assert check(spec)["status"] == "current"


def test_a_file_list_that_names_a_folder_removes_nothing(layout):
    _, spec = layout
    render_skill(spec)
    (spec / "references" / "mine").mkdir()
    marker = json.loads((spec / ".skill-layer.json").read_text())
    marker["files"] += ["references/mine", "references/a\0b"]
    (spec / ".skill-layer.json").write_text(json.dumps(marker))
    assert render_skill(spec)["status"] == "rendered"
    assert (spec / "references" / "mine").is_dir()


def test_force_names_what_it_replaces_and_never_writes_through_a_link(layout, tmp_path):
    core, spec = layout
    render_skill(spec)
    (core / "references" / "notes.md").write_text("the core's\n")
    outside = tmp_path / "outside.md"
    outside.write_text("mine\n")
    (spec / "references" / "notes.md").symlink_to(outside)
    with pytest.raises(FileExistsError):
        render_skill(spec)
    assert render_skill(spec, force=True)["replaced"] == ["references/notes.md"]
    assert outside.read_text() == "mine\n"
    assert (spec / "references" / "notes.md").read_text() == "the core's\n"


def test_a_folder_in_the_way_is_never_replaced(layout):
    core, spec = layout
    render_skill(spec)
    (core / "references" / "notes.md").write_text("the core's\n")
    (spec / "references" / "notes.md").mkdir()
    with pytest.raises(FileExistsError, match="folder"):
        render_skill(spec, force=True)


@pytest.mark.skipif(os.name == "nt", reason="a backslash separates folders there")
def test_a_backslash_in_a_file_name_is_no_folder(layout):
    core, spec = layout
    (core / "references" / "a\\b.md").write_text("the core's\n")
    render_skill(spec)
    own = spec / "references" / "a" / "b.md"
    own.parent.mkdir()
    own.write_text("mine\n")
    render_skill(spec)
    assert own.read_text() == "mine\n"


def test_force_never_replaces_a_file_through_a_linked_folder(layout, tmp_path):
    core, spec = layout
    render_skill(spec)
    shared = tmp_path / "shared"
    shared.mkdir()
    (shared / "notes.md").write_text("mine\n")
    (spec / "references" / "sub").symlink_to(shared, target_is_directory=True)
    (core / "references" / "sub").mkdir()
    (core / "references" / "sub" / "notes.md").write_text("the core's\n")
    with pytest.raises(FileExistsError, match="linked folder"):
        render_skill(spec, force=True)
    assert (shared / "notes.md").read_text() == "mine\n"


def test_a_file_where_a_folder_has_to_go_stops_the_render_before_any_change(layout):
    core, spec = layout
    (core / "references" / "old.md").write_text("old\n")
    render_skill(spec)
    (core / "references" / "old.md").unlink()
    (spec / "references" / "sub").write_text("mine\n")
    (core / "references" / "sub").mkdir()
    (core / "references" / "sub" / "a.md").write_text("a\n")
    with pytest.raises(FileExistsError, match="folder"):
        render_skill(spec, force=True)
    assert (spec / "references" / "old.md").exists()


@pytest.mark.skipif(os.name == "nt", reason="a backslash separates folders there")
def test_an_old_list_keeps_a_name_that_holds_a_backslash(layout):
    core, spec = layout
    (core / "references" / "a\\b.md").write_text("the core's\n")
    render_skill(spec)
    _as_rendered_before_the_marker(
        spec, ["references/calendars.md", "references/a\\b.md"]
    )
    own = spec / "references" / "a" / "b.md"
    own.parent.mkdir()
    own.write_text("mine\n")
    (core / "references" / "a\\b.md").write_text("changed\n")
    assert render_skill(spec)["status"] == "rendered"
    assert own.read_text() == "mine\n"
