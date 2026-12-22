"""Layer a specialisation over a core skill: core + keyed overlay -> one rendered SKILL.md.

A **core** skill is generic (no client, no project). A **specialisation** adapts it for one
client or domain without copying it. The specialisation's source is a small
``overlay.yaml`` in its own skill folder; :func:`render_skill` writes that folder's
``SKILL.md`` from the core's current text plus the overlay, and copies the core's
``references/``, ``scripts/`` and ``assets/`` beside it so the folder travels alone. Re-render
and every improvement to the core flows in; nothing is merged by hand.

The model reading the rendered skill sees **one document with no contradictions**: values
are substituted, overridden rules are replaced in place, removed rules are gone. That is the
point of rendering instead of loading two skills side by side, where the model would have
to decide which of two conflicting lines wins (and does so unreliably).

What a core declares, so a layer can address it by key instead of by line:

- an ``## Extension points`` table: ``| `key` | default | meaning |``; a layer sets values
  with ``set: {key: value}``;
- rule IDs: a rule is a line (list item or paragraph) starting ``**TR-3**``; a layer
  overrides or removes it with ``rule: TR-3``. A ``{heading, quote}`` anchor reaches any
  other passage, as an escape hatch the lint counts.

``overlay.yaml``::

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

Items carry Debian DEP-3's provenance fields (``origin``, ``forwarded``) so that a rule
useful to every client (``class: mechanic``) is noticed and sent upstream to the core
instead of living on as a local patch: :func:`check` lists them.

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
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path, PurePosixPath
from typing import Any

import yaml

from skill import overlay as _engine
from skill.base import parse_frontmatter, render_frontmatter
from skill.overlay import (  # noqa: F401  (re-exported: the engine is skill.overlay)
    EXTENSION_HEADING,
    ITEM_CLASSES,
    ITEM_KINDS,
    ITEM_STATUSES,
    extension_points,
    locate,
    rule_span,
    section_span,
)
from skill.tree import files_digest, tree_files
from skill.util import LAYER_MARKER

OVERLAY_FILE = "overlay.yaml"
SKILL_FILE = "SKILL.md"
#: The folders of a core copied beside the rendered SKILL.md.
RESOURCE_DIRS = ("references", "scripts", "assets")
#: The name in this host's GENERATED line.
MARKER = "skill layer"
_SOURCE = f"change {OVERLAY_FILE}, then run `skill layer-render`."


# --------------------------------------------------------------------------- reading


def load_overlay(path: str | Path) -> dict:
    """The overlay mapping from ``overlay.yaml`` (or a skill folder holding one)."""
    path = Path(path)
    if path.is_dir():
        path = path / OVERLAY_FILE
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    for key in ("name", "description", "core"):
        if not data.get(key):
            raise ValueError(f"{path}: overlay needs a {key!r}")
    return data


def default_core_dirs(project: str | Path = ".") -> list[Path]:
    """Where a core named by bare name is looked up, in order.

    The project's own skill folders (``.claude/skills``, ``.agents/skills``), then every
    Claude Code home's ``skills`` (``claude_homes()``: ``~/.claude``, ``~/.claude-*``,
    ``CLAUDE_CONFIG_DIR``), then ``~/.agents/skills``.
    """
    from skill.bundled import claude_homes

    project = Path(project)
    dirs = [project / ".claude" / "skills", project / ".agents" / "skills"]
    dirs += [home / "skills" for home in claude_homes()]
    dirs.append(Path("~/.agents/skills").expanduser())
    return dirs


def _search_dirs(search_dirs) -> list[Path]:
    if search_dirs is None:
        search_dirs = default_core_dirs()
    return [Path(d).expanduser() for d in search_dirs]


def find_core(
    ref: str, *, search_dirs=None, relative_to: str | Path | None = None
) -> Path:
    """The folder of the core skill ``ref``: a path, or a name looked up in search dirs.

    Search order for a name: ``search_dirs``, by default :func:`default_core_dirs`.
    """
    as_path = Path(ref).expanduser()
    if "/" in ref or as_path.is_absolute():
        if not as_path.is_absolute() and relative_to is not None:
            as_path = Path(relative_to) / as_path
        if (as_path / SKILL_FILE).is_file():
            return as_path.resolve()
        raise FileNotFoundError(f"no {SKILL_FILE} under core path {as_path}")
    dirs = _search_dirs(search_dirs)
    for d in dirs:
        if (d / ref / SKILL_FILE).is_file():
            return (d / ref).resolve()
    raise FileNotFoundError(
        f"core skill {ref!r} not found in {[str(d) for d in dirs]}; "
        "pass search_dirs or give the core as a path"
    )


def _resource_files(core_dir: Path) -> dict[str, Path]:
    """``{path relative to the core: path}`` of the files copied beside the SKILL.md."""
    return {
        f"{sub}/{rel}": path
        for sub in RESOURCE_DIRS
        for rel, path in sorted(tree_files(core_dir / sub).items())
        if path.is_file()  # not a dangling link
    }


def core_fingerprint(core_dir: str | Path) -> str:
    """A short hash of the core's SKILL.md and resources: changes when the core changes."""
    core_dir = Path(core_dir)
    files = {SKILL_FILE: core_dir / SKILL_FILE, **_resource_files(core_dir)}
    return files_digest(files)[:16]


def _git_commit(path: Path) -> str | None:
    try:
        out = subprocess.run(
            ["git", "-C", str(path), "log", "-1", "--format=%h", "--", "."],
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return out.stdout.strip() or None


# --------------------------------------------------------------------------- engine


def lint(overlay: dict, core_body: str) -> list[dict]:
    """Problems of an overlay against its core: each ``{level, code, item, message}``.

    ``error`` stops a render (an unknown key, a missing target, no reason); ``warning``
    does not (an anchor by quote instead of by rule ID, a mechanic not sent upstream).
    The engine is :func:`skill.overlay.lint`. This host renders no ``frontmatter:``
    block (the core's tool list is never widened), so an overlay with one is refused.
    """
    findings = _engine.lint(overlay, core_body)
    if overlay.get("frontmatter"):
        findings.append({"level": "error", "code": "frontmatter-unsupported",
                         "item": "frontmatter",
                         "message": "skill layer does not apply a frontmatter block: "
                         "set name and description at the top of overlay.yaml"})  # fmt: skip
    return findings


def apply_overlay(core_body: str, overlay: dict) -> str:
    """The core body with the overlay's values set and its items applied
    (:func:`skill.overlay.apply`)."""
    return _engine.apply(core_body, overlay)


def _stamp(content: str) -> str:
    return _engine.stamp(content, marker=MARKER, source=_SOURCE)


def _unstamp(text: str) -> tuple[str | None, str]:
    return _engine.unstamp(text, marker=MARKER)


def render(overlay: dict, core_dir: str | Path) -> str:
    """The rendered ``SKILL.md`` text (stamped) for ``overlay`` over the core in ``core_dir``."""
    core_dir = Path(core_dir)
    core_meta, core_body = parse_frontmatter(
        (core_dir / SKILL_FILE).read_text(encoding="utf-8")
    )
    core_name = core_meta.get("name") or core_dir.name
    metadata = {
        **(overlay.get("metadata") or {}),
        "specialises": core_name,
    }
    if commit := _git_commit(core_dir):
        metadata["core-commit"] = commit
    meta = {"name": overlay["name"], "description": overlay["description"].strip()}
    for key in (
        "license",
        "allowed-tools",
        "compatibility",
    ):  # the core's, never widened
        if key in core_meta:
            meta[key] = core_meta[key]
    meta["metadata"] = {k: str(v) for k, v in metadata.items()}
    preamble = (overlay.get("preamble") or "").strip() or (
        f"This skill is the core skill `{core_name}` specialised by `{overlay['name']}`. "
        "Follow it as one skill: the values, overrides and additions of the "
        "specialisation are already applied below, so no rule here conflicts with another."
    )
    body = apply_overlay(core_body.lstrip("\n"), overlay)
    content = render_frontmatter(meta) + f"\n> {preamble}\n\n" + body
    return _stamp(content)


def _files_in_the_way(
    core_dir: Path, skill_dir: Path, previous: set[str], *, force: bool = False
) -> list[str]:
    """The layer's own files that stand where a file of the core goes: ``FileExistsError``,
    unless ``force`` says to replace them. Never replaced: a folder there, a file where a
    folder has to go, and a file reached through a linked folder."""
    found = []
    core_files = _resource_files(core_dir)
    stale = previous - set(core_files)  # removed before the copy
    for rel, src in core_files.items():
        dst = skill_dir / rel
        for folder in PurePosixPath(rel).parents[:-1]:
            at = skill_dir / folder
            if at.exists() and not at.is_dir() and str(folder) not in stale:
                raise FileExistsError(f"{at} is a file where the core has a folder")
        if dst.is_dir():
            raise FileExistsError(f"{dst} is a folder where the core has a file {rel}")
        if (
            rel in previous
            or not (dst.exists() or dst.is_symlink())
            or (dst.is_file() and dst.read_bytes() == src.read_bytes())
        ):
            continue
        if not force:
            raise FileExistsError(
                f"{dst} exists and is not a copy of the core's {rel}: "
                "keep the layer's own files under a different name, or pass force to "
                f"replace it (needed once when {LAYER_MARKER} was lost)"
            )
        if dst.parent.resolve() != skill_dir.resolve() / PurePosixPath(rel).parent:
            raise FileExistsError(
                f"{dst} is not a copy of the core's {rel}, and stands in a linked folder"
            )
        found.append(rel)
    return found


def _copy_resources(core_dir: Path, skill_dir: Path) -> list[str]:
    copied = []
    for rel, src in _resource_files(core_dir).items():
        dst = skill_dir / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        if dst.is_symlink():  # replaced itself, never written through
            dst.unlink()
        shutil.copy2(src, dst)
        copied.append(rel)
    return copied


def _read_marker(skill_dir: Path) -> dict | None:
    """What the last render recorded, ``{core, fingerprint, files}``; ``None`` when absent."""
    try:
        data = json.loads((skill_dir / LAYER_MARKER).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _write_marker(skill_dir: Path, *, core: str, fingerprint: str, files) -> None:
    data = {"core": core, "fingerprint": fingerprint, "files": sorted(files)}
    text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    (skill_dir / LAYER_MARKER).write_text(text, encoding="utf-8")


def _rendered_metadata(skill_md: Path) -> dict:
    if not skill_md.exists():
        return {}
    meta, _ = parse_frontmatter(skill_md.read_text(encoding="utf-8"))
    metadata = meta.get("metadata")
    return metadata if isinstance(metadata, dict) else {}


def _is_copied_path(rel) -> bool:
    """Whether ``rel`` can be a file a render copied: the list decides what is removed.

    >>> [_is_copied_path(p) for p in ("references/a.md", "references/../SKILL.md", "/etc/x", "notes/a.md")]
    [True, False, False, False]
    """
    if "\0" in rel:
        return False
    parts = PurePosixPath(rel).parts
    return len(parts) > 1 and parts[0] in RESOURCE_DIRS and ".." not in parts


def _previous_files(skill_dir: Path) -> set[str]:
    """The files the last render copied from the core: from the layer marker, or from the
    ``core-files`` metadata of a SKILL.md rendered before there was one."""
    marker = _read_marker(skill_dir)
    if marker is not None:
        files = marker.get("files")
        names = (
            [f for f in files if isinstance(f, str)] if isinstance(files, list) else []
        )
    else:
        metadata = _rendered_metadata(skill_dir / SKILL_FILE)
        # one spelling per file: that list, written on Windows, holds backslashes (elsewhere
        # a name may hold one)
        names = [
            f
            if os.sep == "/" and (skill_dir / f).is_file()
            else f.strip().replace("\\", "/")
            for f in str(metadata.get("core-files") or "").split(",")
        ]
    return set(filter(_is_copied_path, names))


def render_skill(
    skill_dir: str | Path, *, search_dirs=None, force: bool = False, write: bool = True
) -> dict:
    """Render ``skill_dir/SKILL.md`` from its ``overlay.yaml`` and the core.

    Refuses (``status: "refused"``) when the lint finds an error, or when the existing
    SKILL.md was edited by hand (unless ``force``). A file in the way of one of the core's
    raises ``FileExistsError``; ``force`` replaces it, and ``replaced`` names it. Returns
    ``{status, path, findings}``.
    """
    skill_dir = Path(skill_dir)
    overlay = load_overlay(skill_dir)
    core_dir = find_core(
        overlay["core"], search_dirs=search_dirs, relative_to=skill_dir
    )
    core_body = parse_frontmatter((core_dir / SKILL_FILE).read_text(encoding="utf-8"))[
        1
    ]
    findings = lint(overlay, core_body)
    target = skill_dir / SKILL_FILE
    result = {"path": str(target), "core": str(core_dir), "findings": findings}
    if any(f["level"] == "error" for f in findings):
        return {**result, "status": "refused"}
    if not force and file_status(target) == "hand-edited":
        return {**result, "status": "refused",
                "findings": findings + [{"level": "error", "code": "hand-edited",
                                         "item": SKILL_FILE,
                                         "message": "SKILL.md was edited by hand; move the "
                                         "change into overlay.yaml, or pass force"}]}  # fmt: skip
    text = render(overlay, core_dir)
    if not write:
        return {**result, "status": "rendered", "text": text}
    previous = _previous_files(skill_dir)
    replaced = _files_in_the_way(core_dir, skill_dir, previous, force=force)
    # before the copy: on a case-insensitive disk a renamed file is the same file
    for stale in previous - set(_resource_files(core_dir)):
        path = skill_dir / stale
        if path.is_file() or path.is_symlink():  # never a folder of that name
            path.unlink()
    copied = _copy_resources(core_dir, skill_dir)
    target.write_text(text, encoding="utf-8")
    _write_marker(
        skill_dir,
        core=_rendered_metadata(target)["specialises"],
        fingerprint=core_fingerprint(core_dir),
        files=copied,
    )
    return {**result, "status": "rendered", "copied": copied, "replaced": replaced}


def file_status(path: str | Path) -> str:
    """``missing``, ``generated`` (hash matches), ``hand-edited`` or ``foreign`` (no stamp)."""
    return _engine.file_status(path, marker=MARKER)


def check(skill_dir: str | Path, *, search_dirs=None) -> dict:
    """Is the rendered skill current? ``{status, reasons, findings, upstream}``.

    ``status`` is ``current``, ``stale`` (the core or the overlay changed since the render:
    run ``skill layer-render``), ``hand-edited``, ``unrendered`` or ``broken`` (the lint
    has errors: a target vanished from the core, an unknown key). ``upstream`` lists the
    items marked ``class: mechanic`` that were not forwarded to the core.
    """
    skill_dir = Path(skill_dir)
    overlay = load_overlay(skill_dir)
    core_dir = find_core(
        overlay["core"], search_dirs=search_dirs, relative_to=skill_dir
    )
    core_body = parse_frontmatter((core_dir / SKILL_FILE).read_text(encoding="utf-8"))[
        1
    ]
    findings = lint(overlay, core_body)
    upstream = [f["item"] for f in findings if f["code"] == "not-forwarded"]
    target = skill_dir / SKILL_FILE
    status, reasons = file_status(target), []
    out = {"findings": findings, "upstream": upstream, "core": str(core_dir)}
    if any(f["level"] == "error" for f in findings):
        return {**out, "status": "broken", "reasons": ["the overlay does not apply"]}
    if status in ("missing", "foreign"):
        return {**out, "status": "unrendered", "reasons": [f"SKILL.md is {status}"]}
    if status == "hand-edited":
        return {
            **out,
            "status": "hand-edited",
            "reasons": ["SKILL.md was edited by hand"],
        }
    marker = _read_marker(skill_dir)
    if marker is None:
        reasons.append(
            f"no {LAYER_MARKER} beside SKILL.md: render again to write it "
            "(with force if a file it copied changed in the core since)"
        )
    elif marker.get("fingerprint") != core_fingerprint(core_dir):
        reasons.append(f"the core {marker.get('core')} changed since the render")
    fresh = _unstamp(render(overlay, core_dir))[1]
    current = _unstamp(target.read_text(encoding="utf-8"))[1]
    strip = lambda t: re.sub(r"\n  core-commit: [^\n]*", "", t)  # noqa: E731
    if not reasons and strip(fresh) != strip(current):
        reasons.append(f"{OVERLAY_FILE} changed since the render")
    return {**out, "status": "stale" if reasons else "current", "reasons": reasons}
