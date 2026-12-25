# skill.bundled

Link a package’s bundled skills and agents into one or more Claude homes.

Packages that ship `<pkg>/data/skills/<name>/` (and `<pkg>/data/agents/<name>.md`)
all need the same ~25 lines: link each into `~/.claude/skills` (or several Claude
homes, e.g. a second account’s `CLAUDE_CONFIG_DIR`), idempotently, reporting `ok` /
`install` / `conflict` per asset and never overwriting something that is not ours
without `force`. This is that mechanism, once.

**Pure standard library and self-contained on purpose**: a package that keeps zero
runtime dependencies can copy this file instead of depending on `skill`.

```pycon
>>> import tempfile, pathlib
>>> root = pathlib.Path(tempfile.mkdtemp())
>>> (root / "data/skills/demo").mkdir(parents=True)
>>> _ = (root / "data/skills/demo/SKILL.md").write_text("---\nname: demo\n---\n")
>>> home = root / "home"
>>> [r["action"] for r in install_bundled(root / "data", homes=[home])]
['install']
>>> [r["action"] for r in install_bundled(root / "data", homes=[home])]
['ok']
```

[`uninstall_bundled()`](#skill.bundled.uninstall_bundled) is the way back:

```pycon
>>> [r["action"] for r in uninstall_bundled(root / "data", homes=[home])]
['remove']
```

### Functions

| [`claude_homes`](#skill.bundled.claude_homes)()                                  | Every Claude Code home on this machine: `~/.claude` and `~/.claude-*`.                                                                                                 |
|--------------------------------------------------------------------------------------------------|------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| [`install_bundled`](#skill.bundled.install_bundled)(source_dir, \*[, homes, ...])   | Install a package's bundled skills and agents into each Claude home.                                                                                                   |
| [`install_counts`](#skill.bundled.install_counts)(rows)                            | Totals of [`install_bundled()`](#skill.bundled.install_bundled) rows by action, always with these three keys (and `error` or `orphan` when there is one). |
| [`uninstall_bundled`](#skill.bundled.uninstall_bundled)(source_dir, \*[, homes, ...]) | Remove from each Claude home what [`install_bundled()`](#skill.bundled.install_bundled) placed for a package.                                             |

### skill.bundled.claude_homes()

Every Claude Code home on this machine: `~/.claude` and `~/.claude-*`.

`~/.claude` counts whenever it exists (a fresh home has no `skills` folder yet,
addaix/skill#37); another `~/.claude-*` folder counts when it has a `skills`
folder. `CLAUDE_CONFIG_DIR`, when set, is included even if it has none yet.

```pycon
>>> all(isinstance(h, Path) for h in claude_homes())
True
```

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`Path`](https://docs.python.org/3/library/pathlib.html#pathlib.Path)]

### skill.bundled.install_bundled(source_dir, `*`, homes=None, force=False, dry_run=False, only=None, copy=False, orphans=False)

Install a package’s bundled skills and agents into each Claude home.

`source_dir` holds `skills/<name>/` directories and/or `agents/<name>.md` files
(a package’s `data` folder). `homes` defaults to [`claude_homes()`](#skill.bundled.claude_homes). `only`
names the assets to install (default: all); an unknown name raises `ValueError`.
`copy` places copies instead of links (a link is the default, so upgrading the
package upgrades the skill; a copy is also what happens where symlinks fail, and when
the package runs from a throwaway install, such as `uvx`, whose files go away).
A copy placed here is replaced when the package’s skill changed, without `force`,
as long as nobody edited it. `orphans` adds a row for each asset placed here that the
package no longer ships (dropped or renamed), whatever `only` says;
[`uninstall_bundled()`](#skill.bundled.uninstall_bundled) removes them, except those edited since.
Returns one row per (home, asset) with these keys:

- `home`, `name`: where and which asset;
- `kind`: `"skill"` or `"agent"`;
- `source`: the path the asset is installed from;
- `destination`: the path it is (or would be) installed to;
- `found`: what was at `destination` before: `""` (nothing), `"link"` (a
  symlink, to the source or elsewhere), `"copy"` (a faithful copy of the source)
  or `"other"` (different content), so a caller can say *which* conflict it is;
- `action`: one of
  - `"ok"`: already installed (a link to the source, or an identical copy; where a
    copy is to be placed, a link is replaced by one);
  - `"install"`: installed now (or would be, under `dry_run`);
  - `"conflict"`: something else is at that name; left alone unless `force`.
    A dangling link at that name (its target gone) is not a conflict: it is replaced.
    Also what `force` does not change: a folder that holds the package itself, and
    a home whose `skills` or `agents` is a link into a Python package’s own data
    folder, or into another git checkout where a real file or folder has that name;
  - `"orphan"`: only with `orphans`: placed for an asset that is no longer there;
    `reason` is `no longer shipped`, or why [`uninstall_bundled()`](#skill.bundled.uninstall_bundled) leaves it;
  - `"error"`: it could not be looked at or placed; `reason` says why, a warning
    is given, and the other assets go on.
- `method`: `"symlink"` or `"copy"`; empty when nothing was placed (`ok`,
  `conflict`, `dry_run`);
- `reason`: a short phrase: `not present`, `already linked`, `replacing`
  (something was there and is replaced), `identical copy`, `something else there`,
  `edited since it was installed`, or a sentence for the rarer cases above.

`source_dir` may be relative: it is resolved first, so links point at the real
source whatever the current directory is later.

```pycon
>>> install_bundled("/no/such/folder", homes=["/tmp/never-used"])
[]
```

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)]

### skill.bundled.install_counts(rows)

Totals of [`install_bundled()`](#skill.bundled.install_bundled) rows by action, always with these three keys
(and `error` or `orphan` when there is one).

```pycon
>>> install_counts([{"action": "ok"}, {"action": "install"}, {"action": "ok"}])
{'install': 1, 'ok': 2, 'conflict': 0}
```

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`int`](https://docs.python.org/3/builtins/functions.html#int)]

### skill.bundled.uninstall_bundled(source_dir, `*`, homes=None, package=None, orphans=False, dry_run=False)

Remove from each Claude home what [`install_bundled()`](#skill.bundled.install_bundled) placed for a package.

That is: a link to an asset of `source_dir`, dangling ones included (also those that
lead to where the package was installed before), and a copy with the package’s marker
that nobody edited. Everything else stays: an edited copy, a folder without a marker, a
link through another link, what another package placed, and a copy whose marker does
not tell that it is of `source_dir`: it names another folder of the package, or it is
of a source that is in no package, or an earlier version of this installer made it for
an asset that is no longer there. `orphans` removes only what was placed for an asset that the package no longer
ships (dropped or renamed); it raises `ValueError` for a `source_dir` without a
`skills` or `agents` folder.

Without `orphans`, `source_dir` need not exist any more. The copies are then known
by `package`, the name of the import package (not of the distribution); by default it
is the one that holds `source_dir`, and naming another one raises `ValueError`.

Returns rows with the keys of [`install_bundled()`](#skill.bundled.install_bundled), for what was placed here and
for whatever else has the name of a bundled asset. `action` is `"remove"` (removed
now, or would be under `dry_run`), `"conflict"` (left alone; `reason` says why)
or `"error"`; `method` says what was removed, `"symlink"` or `"copy"`.

```pycon
>>> uninstall_bundled("/no/such/folder", homes=["/tmp/never-used"])
[]
```

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)]
