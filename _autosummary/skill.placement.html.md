# skill.placement

Detect a repository’s skill placement method, and move it to another one.

The methods are named in `misc/docs/skill-placement-methods.md` (addaix/skill#8) and
weighed against each other in `misc/docs/skill-placement-guide.md` (addaix/skill#9):

- `repo-skills` (the default): real files in `skills/<name>/` at the repository root;
- `package-data-skills`: real files in `<pkg>/data/skills/<name>/`;
- `wheel-included-skills`: real files in `skills/<name>/`, which the build copies into
  the wheel as `<pkg>/_skills/` (a hatch `force-include` entry).

In every method `.claude/skills/<name>` is a relative symlink to the real folder (the
bridge Claude Code reads). `plugin-marketplace` is additive, so it is not a target.

[`detect_placement()`](#skill.placement.detect_placement) reports what a repository does now; [`plan_migration()`](#skill.placement.plan_migration)
lists the steps to another method without changing anything, and refuses when a step
could not be done safely; [`apply_migration()`](#skill.placement.apply_migration) checks every step first, then runs
them (`git mv`, re-link the bridge, edit `pyproject.toml` where the edit is
mechanical and verified) and checks the result. Bridge links are POSIX symlinks.

```pycon
>>> method_dir("repo-skills")
'skills'
>>> method_dir("package-data-skills", package_dir="src/my_pkg")
'src/my_pkg/data/skills'
```

### Module Attributes

| [`PLACEMENT_METHODS`](#skill.placement.PLACEMENT_METHODS)   | The methods a repository can be moved to, default first.                         |
|----------------------------------------------------------------------|----------------------------------------------------------------------------------|
| [`DEFAULT_METHOD`](#skill.placement.DEFAULT_METHOD)      | The method a package uses unless a reason in the placement guide says otherwise. |

### Functions

| [`method_dir`](#skill.placement.method_dir)(method, \*[, package_dir])     | The repository-relative folder that holds the real skill files of `method`.   |
|--------------------------------------------------------------------------------------------|-------------------------------------------------------------------------------|
| [`detect_placement`](#skill.placement.detect_placement)([repo_root, package])    | The placement method `repo_root` uses now, with any problem found.            |
| [`plan_migration`](#skill.placement.plan_migration)([repo_root, to, package])  | The steps that move `repo_root` to method `to`.                               |
| [`apply_migration`](#skill.placement.apply_migration)([repo_root, to, package]) | Check every step, run them, and return them with the placement after.         |

### Classes

| [`Placement`](#skill.placement.Placement)(repo_root, method[, package, ...])   | What a repository does now: its method, its skills and its bridge links.                                               |
|-------------------------------------------------------------------------------------------------|------------------------------------------------------------------------------------------------------------------------|
| [`Step`](#skill.placement.Step)(kind, detail[, src, dst, content])        | One change [`apply_migration()`](#skill.placement.apply_migration) makes, or a `manual` one it only prints. |

### skill.placement.DEFAULT_METHOD *= 'repo-skills'*

The method a package uses unless a reason in the placement guide says otherwise.

### skill.placement.PLACEMENT_METHODS *= ('repo-skills', 'package-data-skills', 'wheel-included-skills')*

The methods a repository can be moved to, default first.

### *class* skill.placement.Placement(repo_root, method, package=None, package_dir=None, backend=None, skills=dict(), others=list(), linked=list(), bridge=dict(), problems=list())

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

What a repository does now: its method, its skills and its bridge links.

#### bridge *: [dict](https://docs.python.org/3/builtins/stdtypes.html#dict)[[str](https://docs.python.org/3/builtins/stdtypes.html#str), [str](https://docs.python.org/3/builtins/stdtypes.html#str)]*

`{name: link target}` for `.claude/skills` links; `""` for a real folder.

#### *property* duplicates *: [dict](https://docs.python.org/3/builtins/stdtypes.html#dict)[[str](https://docs.python.org/3/builtins/stdtypes.html#str), [list](https://docs.python.org/3/builtins/stdtypes.html#list)[[str](https://docs.python.org/3/builtins/stdtypes.html#str)]]*

Skills with real files in more than one place.

#### linked *: [list](https://docs.python.org/3/builtins/stdtypes.html#list)[[str](https://docs.python.org/3/builtins/stdtypes.html#str)]*

never moved.

* **Type:**
  Skill folders in a placement location that are symlinks

#### method *: [str](https://docs.python.org/3/builtins/stdtypes.html#str)*

One of [`PLACEMENT_METHODS`](#skill.placement.PLACEMENT_METHODS), or `claude-only` (real files only in
`.claude/skills`), `mixed` (more than one location) or `none`.

#### others *: [list](https://docs.python.org/3/builtins/stdtypes.html#list)[[str](https://docs.python.org/3/builtins/stdtypes.html#str)]*

Skill folders outside every placement location (test fixtures, a second
package): reported, never moved.

#### skills *: [dict](https://docs.python.org/3/builtins/stdtypes.html#dict)[[str](https://docs.python.org/3/builtins/stdtypes.html#str), [list](https://docs.python.org/3/builtins/stdtypes.html#list)[[str](https://docs.python.org/3/builtins/stdtypes.html#str)]]*

`{name: [repo-relative folders holding its real files]}`, in placement
locations only.

### *class* skill.placement.Step(kind, detail, src=None, dst=None, content=None)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

One change [`apply_migration()`](#skill.placement.apply_migration) makes, or a `manual` one it only prints.

### skill.placement.apply_migration(repo_root='.', to='repo-skills', `*`, package=None)

Check every step, run them, and return them with the placement after.

The checks of [`plan_migration()`](#skill.placement.plan_migration) run before the first change. Moves use
`git mv` for tracked folders, so history follows. `manual` steps are
returned, not run. Raises `RuntimeError` when the result is not `to` or has
a problem it did not have before, unless a manual step explains why.

* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`Step`](#skill.placement.Step)], [`Placement`](#skill.placement.Placement)]

### skill.placement.detect_placement(repo_root='.', `*`, package=None)

The placement method `repo_root` uses now, with any problem found.

* **Return type:**
  [`Placement`](#skill.placement.Placement)

### skill.placement.method_dir(method, `*`, package_dir=None)

The repository-relative folder that holds the real skill files of `method`.

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### skill.placement.plan_migration(repo_root='.', to='repo-skills', `*`, package=None)

The steps that move `repo_root` to method `to`. Changes nothing.

Raises `ValueError` when a step could not be done safely: a skill with real
files in two places (which copy is real is the maintainer’s call), a
destination that already exists, a real non-skill folder where a bridge link
goes.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`Step`](#skill.placement.Step)]
