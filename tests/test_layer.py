"""Layering a specialisation over a core skill: render, check, refuse."""

from pathlib import Path

import pytest
import yaml

from skill.base import parse_frontmatter
from skill.layer import check, file_status, lint, render_skill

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
