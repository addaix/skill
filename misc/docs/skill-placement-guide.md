# Choosing where a package's skills live

The one place that weighs the skill placement methods against each other, for the people who maintain and use a package and for the agents that do. The methods and the default were decided in [`skill-placement-methods.md`](skill-placement-methods.md) ([addaix/skill#8](https://github.com/addaix/skill/issues/8)); the reasoning behind them is in [`skill_distribution_analysis.md`](skill_distribution_analysis.md) and [`skill-management-best-practices.md`](skill-management-best-practices.md). The `skill-package-setup` skill points here, and `skill placement` / `skill migrate-placement` act on it.

**Default: `repo-skills`.** Pick another method only when one of the questions below says so.

## The methods in one line each

| Method | Real files | In the wheel? |
|---|---|---|
| `repo-skills` (default) | `skills/<name>/` at the repository root | no |
| `package-data-skills` | `<pkg>/data/skills/<name>/` | yes, as package data |
| `wheel-included-skills` | `skills/<name>/` at the root, copied into the wheel as `<pkg>/_skills/` at build time | yes, copied at build |
| `plugin-marketplace` (additive) | any of the above, plus `.claude-plugin/` manifests | as the base method |

In every method the real files live in one non-hidden place, and `.claude/skills/<name>` is a relative symlink to it (Claude Code reads only `.claude/skills/`).

## Pros and cons

### For the people involved

| Method | Maintainer | User of the package |
|---|---|---|
| `repo-skills` | ✅ Nothing to configure: no build settings, nothing to keep in step. ✅ The layout every example in the ecosystem uses, so a newcomer finds the skills at once. ✅ Skills stay out of every install of the code (servers, CI). | ✅ `gh skill install <owner>/<repo> <name> --agent <host>` works for every host, with `@vX.Y.Z` pinning and `gh skill update`. ❌ A second step after `pip install`. ❌ Needs `gh` (2.90+) and network, or a clone. |
| `package-data-skills` | ✅ One folder inside the package; hatchling ships it with no extra settings (setuptools needs `package-data`). ❌ Off the convention: a reader browsing the repository looks for `skills/` first. ❌ Skill bytes in every wheel, needed or not. | ✅ Skills arrive with `pip install`, offline included; `skill install-from-package <dist>` links them into a host. ✅ The same `gh skill install` line works too (the nested `**/skills/*` glob finds them). ❌ Still a second command to reach a host: pip has no post-install hook. |
| `wheel-included-skills` | ✅ Conventional `skills/` layout and skills in the wheel. ❌ Build configuration to keep: hatch `force-include` (one table), or a `setup.py` for setuptools; `skill check-wheel-skills` must be run on the built wheel. ❌ Skill bytes in every wheel. | ✅ Both install paths, as `package-data-skills`. ❌ The same second command. |
| `plugin-marketplace` | ✅ Bundles skills with commands, agents and MCP servers as one unit. ❌ Manifests to maintain; schema still settling. | ✅ `/plugin install` inside Claude Code. ❌ Claude Code only: Copilot, Codex, Cursor and Gemini users get nothing from it. |

### For agents

| Method | An agent editing the repository | An agent installing or using the skills |
|---|---|---|
| `repo-skills` | ✅ One obvious place (`skills/`); `find . -name SKILL.md` and `gh skill` agree. | ✅ `gh skill install` records provenance (repo, ref, tree sha) so an agent can tell which version it has and update it. ❌ In a sandbox with no network or no `gh`, it cannot get them from the installed package. |
| `package-data-skills` | ✅ One place, inside the package, beside the code it documents. ❌ An agent that assumes the convention looks in `skills/` first and may create a duplicate there (`gh skill` then reports two skills of the same name). | ✅ Reachable from the installed distribution with no network (`skill install-from-package`). ❌ A copy installed from the wheel drifts from the repository version silently unless reinstalled. |
| `wheel-included-skills` | ✅ Conventional `skills/`. ❌ The `<pkg>/_skills/` copy exists only in the wheel: an agent must never create that folder in the repository (it would duplicate every skill). | ✅ Both paths, as `package-data-skills`. |
| `plugin-marketplace` | ❌ A second description of the same skills to keep consistent. | ✅ Native to Claude Code agents. ❌ Invisible to every other host. |

## The questions that decide it

Ask them in order; the first one that settles it decides.

1. **Are the skills for the package's maintainers only** (`<pkg>-dev-…`, `metadata.audience: developers`), or is the repository not a pip package at all? → `repo-skills`. A maintainer skill never ships in a wheel.
2. **Do the skills only need to reach users who have `gh` and a network?** → `repo-skills`. If some users have pip but no `gh` or no network (offline or air-gapped installs, locked-down hosts, agents in a sandbox), go on.
3. **Do you want the conventional top-level `skills/` layout as well?** Yes, and the build backend is hatchling (or you accept a `setup.py` for setuptools) → `wheel-included-skills`. No, or the skills already live in `<pkg>/data/skills/` and the maintainer is content there → `package-data-skills`.
4. **Independently: does the package also ship Claude Code commands, agents or MCP servers that should install together?** → add `plugin-marketplace` on top of the method chosen above.

An existing `<pkg>/data/skills/` repository is already on a supported method: move it only when its maintainer wants the default.

## Moving between methods

```bash
skill placement .                                  # which method this repository uses, and any problem
skill migrate-placement . --to repo-skills         # dry run: prints the plan, changes nothing
skill migrate-placement . --to repo-skills --apply # git mv the skills, re-link .claude/skills, edit pyproject, validate
```

`migrate-placement` first checks every step and refuses, changing nothing, when one is unsafe (a skill with real files in two places, a destination that already exists, a real folder where a bridge link goes). Then it moves the real skill folders with `git mv` (history follows), rewrites each `.claude/skills/<name>` bridge link to the new place, edits `pyproject.toml` where the change is mechanical (the hatch `force-include` entry of `wheel-included-skills`), and checks afterwards that every skill exists once and every bridge link resolves. A pyproject edit is made only when the result parses and changes nothing else; otherwise, and for setuptools package data or a `setup.py`, it prints a manual step, as it does for code and config files that name a package-data folder it emptied. Skill folders outside the placement locations (test fixtures, another package's skills) are left alone. Bridge links are POSIX symlinks; on Windows they need Developer Mode or `core.symlinks`. `plugin-marketplace` is additive, so it is not a migration target.
