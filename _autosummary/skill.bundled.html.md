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

### Functions

| [`claude_homes`](#skill.bundled.claude_homes)()                                | Every Claude Code home on this machine: `~/.claude` and `~/.claude-*`.                                                   |
|------------------------------------------------------------------------------------------------|--------------------------------------------------------------------------------------------------------------------------|
| [`install_bundled`](#skill.bundled.install_bundled)(source_dir, \*[, homes, ...]) | Install a package's bundled skills and agents into each Claude home.                                                     |
| [`install_counts`](#skill.bundled.install_counts)(rows)                          | Totals of [`install_bundled()`](#skill.bundled.install_bundled) rows by action, always with all three keys. |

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

### skill.bundled.install_bundled(source_dir, `*`, homes=None, force=False, dry_run=False, only=None, copy=False)

Install a package’s bundled skills and agents into each Claude home.

`source_dir` holds `skills/<name>/` directories and/or `agents/<name>.md` files
(a package’s `data` folder). `homes` defaults to [`claude_homes()`](#skill.bundled.claude_homes). `only`
names the assets to install (default: all); an unknown name raises `ValueError`.
`copy` places copies instead of links (a link is the default, so upgrading the
package upgrades the skill; a copy is also what happens where symlinks fail).
Returns one row per (home, asset) with these keys:

- `home`, `name`: where and which asset;
- `kind`: `"skill"` or `"agent"`;
- `source`: the path the asset is installed from;
- `destination`: the path it is (or would be) installed to;
- `found`: what was at `destination` before: `""` (nothing), `"link"` (a
  symlink, to the source or elsewhere), `"copy"` (a faithful copy of the source)
  or `"other"` (different content), so a caller can say *which* conflict it is;
- `action`: one of
  - `"ok"`: already installed (a link to the source, or an identical copy);
  - `"install"`: installed now (or would be, under `dry_run`);
  - `"conflict"`: something else is at that name; left alone unless `force`.
    A dangling link at that name (its target gone) is not a conflict: it is replaced.
- `method`: `"symlink"` or `"copy"`; empty when nothing was placed (`ok`,
  `conflict`, `dry_run`);
- `reason`: a short phrase: `not present`, `already linked`, `replacing`
  (something was there and is replaced), `identical copy` or `something else there`.

`source_dir` may be relative: it is resolved first, so links point at the real
source whatever the current directory is later.

```pycon
>>> install_bundled("/no/such/folder", homes=["/tmp/never-used"])
[]
```

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)]

### skill.bundled.install_counts(rows)

Totals of [`install_bundled()`](#skill.bundled.install_bundled) rows by action, always with all three keys.

```pycon
>>> install_counts([{"action": "ok"}, {"action": "install"}, {"action": "ok"}])
{'install': 1, 'ok': 2, 'conflict': 0}
```

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`int`](https://docs.python.org/3/builtins/functions.html#int)]
