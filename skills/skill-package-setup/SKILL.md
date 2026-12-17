---
name: skill-package-setup
description: >-
  Canonical, agent-agnostic policy for WHERE a package's AI agent skills live
  and HOW they are distributed so they're discoverable by `gh skill` (and any
  agent host — Copilot, Cursor, Codex, Gemini, Claude) AND, where wanted,
  shipped with `pip install`. Use this skill to set up skills for a new package,
  migrate an existing repo to the canonical layout, consolidate skills scattered
  across `.claude/skills/` / `skills/` / `{pkg}/data/skills/`, make every
  SKILL.md spec-clean, or answer "where should my package's skills live". Also
  the authority other skills defer to (e.g. wads-skillify). Triggers on "set up
  skills", "where should skills live", "make skills gh-skill installable",
  "migrate/restructure the skills layout", "skillify this repo". Maintainer skill.
metadata:
  audience: developers
---

# Skill package setup — canonical layout & distribution

The **source of truth** for where a package's skills live and how they ship.
Agent-agnostic; other tooling (e.g. `wads-skillify`) defers here for layout and
spec compliance. Two flows: **set up** a new package, or **migrate** an existing
one. Detail lives in the references — read on demand:

- `references/canonical-layout-and-distribution.md` — the discovery facts, the
  full distribution matrix, the SKILL.md spec, and the `gh skill` surface.
- `references/migration-runbook.md` — exact commands for both flows.

Golden rule: **observe, don't invent.** Every layout move is shown as a plan
before it's applied; never break tests without asking.

## Who discovers what (why layout matters)

| Location | `gh skill` discovers? | Claude Code reads? | Ships via `pip`? |
|---|---|---|---|
| `{pkg}/data/skills/<name>/` | **yes** — `gh skill` matches any non-hidden `**/skills/*/SKILL.md` (nested-prefix glob) | no | **yes** (inside the package) |
| `skills/<name>/` (repo root) | **yes** — same glob, the ecosystem-wide convention | no | no |
| `.claude/skills/<name>/` | no — hidden dirs skipped (unless `--allow-hidden-dirs`) | **yes** | no |
| `.agents/skills/<name>/` | install *destination* for Copilot/Cursor/Codex/Gemini | no | no |

Key fact (confirmed against the `gh skill` manual): **`gh skill` discovers a
`skills/` directory at ANY non-hidden depth**, so `{pkg}/data/skills/` is a
first-class `gh skill` source — not a fallback. No single location serves
everyone, though: Claude Code reads only `.claude/skills/`. Hence the rule.

## The rule (memorize this)

**Real skill files live in exactly ONE non-hidden location, with relative
per-skill symlinks in `.claude/skills/`.** Pick a named placement method
(decision record: `misc/docs/skill-placement-methods.md`, addaix/skill#8):

| Method | Real-files location | In the wheel? |
|---|---|---|
| **`repo-skills`** — the default, for every repo, pip packages included | **`skills/<name>/`** at the repo root — the ecosystem convention | no: users run `gh skill install` |
| **`package-data-skills`** — only when the maintainer wants skills inside the wheel | `{pkg}/data/skills/<name>/` — ships via pip AND `gh skill`-discoverable | yes |
| **`wheel-included-skills`** — repo layout, plus a build-time copy into the wheel | `skills/<name>/` at the root; hatch `force-include` copies it to `{pkg}/_skills` | yes |

**Templates a package renders into OTHER projects are not skills of the package.** The owner's fleet tooling (`priv pkg add-package`, `skill link-skills`) links every folder under `{pkg}/data/skills/` into each Claude home at user level. A package that ships per-project skill templates (skills it writes into a project it sets up, not skills its users install) keeps them outside any `skills/` folder, e.g. `{pkg}/data/project_skills/`, and has a test that keeps them out of `data/skills/`. Otherwise they leak into every session and leave dangling links when moved.

**Choosing.** The pros and cons for maintainers, users and agents are in
`misc/docs/skill-placement-guide.md` (the one place they are kept). Ask, in order;
the first that settles it decides:

1. Maintainer-only skills (`<pkg>-dev-…`), or not a pip package? → `repo-skills`.
2. Do the skills only need to reach users who have `gh` and a network?
   → `repo-skills`. (Offline, locked-down hosts, sandboxed agents: go on.)
3. Skills must ride in the wheel, and you want the conventional `skills/` layout too (hatchling, or a
   `setup.py` for setuptools)? → `wheel-included-skills`; otherwise
   `package-data-skills`.
4. Separately: also shipping Claude Code commands, agents or MCP servers?
   → add `plugin-marketplace` on top.

**Default: `repo-skills`.** `skill placement .` names the method a repository
uses (and any duplicate or broken bridge link); `skill migrate-placement . --to
<method>` prints the plan, and `--apply` runs it (`git mv`, re-link
`.claude/skills`, the hatch `force-include` edit, then a check).

pip has no post-install hook, so no method puts skills into an agent host by
itself: the README's `gh skill install … --agent <host>` line is the install
story for every host. Don't move an existing `{pkg}/data/skills/` repo unless
its maintainer asks: `package-data-skills` is a supported method.

- **Never both.** Real files in both `skills/` and `{pkg}/data/skills/` means
  `gh skill` reports duplicate skills. The Step-0 `find` in the runbook is your
  duplicate check.
- **`.claude/skills/<name>` is a relative symlink** into the chosen location
  (`../../skills/<name>` or `../../<pkg>/data/skills/<name>`) — Claude Code
  doesn't read the canonical dirs, so this bridge is required. Symlink per skill,
  never the whole `.claude/skills/` dir (Claude writes `.system/` files there).
- **Don't publish symlinks as the source.** Whether `gh skill` dereferences a
  committed symlink at the *source* path is undocumented — keep real files in the
  canonical path; use symlinks only as the `.claude/skills/` bridge.

## Decide: new vs migrate

1. Inventory: `find . -name SKILL.md -not -path './.git/*'` + `ls -la .claude/skills`.
2. No skills anywhere → **Flow A (new)**. Skills already exist → **Flow B (migrate)**.

## Flow A — new package

1. Pick the placement method per the rule (default `repo-skills`: `skills/`;
   `{pkg}/data/skills/` only if the maintainer asks for `package-data-skills`).
2. Scaffold `…/<pkg>-quickstart/SKILL.md` with spec-valid frontmatter
   (`name` == folder name, lowercase `[a-z0-9-]`; `description` ≤ 1024 chars,
   packed with trigger keywords). Use **skill-build**/**skill-creator** for content.
3. Add relative per-skill symlinks in `.claude/skills/` (`ln -s ../../skills/<name> .claude/skills/<name>`). Not `skill link-skills .`: it installs into a Claude home with absolute links, and an absolute link committed to a repo carries a local path.
4. Classify audience (consumer vs developer) — reuse **skill-enable**'s signal
   lists. Prefix maintainer skills `<pkg>-dev-…`; put `metadata.audience` in
   frontmatter.
5. Only for `package-data-skills` / `wheel-included-skills`: wire the wheel
   (package-data, or hatch `force-include`; **skill-enable** owns the mechanics).
6. README "Skills" section with `gh skill install <owner>/<repo> <name>` lines
   (**skill-docs** can generate it).
7. Validate (`gh skill publish --dry-run`, or `skill validate`/`skills-ref
   validate`), then `gh skill publish` and tag a release for `@vX.Y.Z` pinning.

## Flow B — migrate an existing repo

Between two named methods (or out of `.claude/skills/`), `skill migrate-placement
. --to <method>` does steps 3 and 6 mechanically; run it without `--apply` first.
Full commands in `references/migration-runbook.md`. Shape:

1. **Inventory** real files vs symlinks; detect duplicates across locations.
2. **Choose** the one canonical location (rule above).
3. **Relocate** real dirs there with `git mv` (e.g. out of `.claude/skills/`),
   leaving relative symlinks behind.
4. **Consolidate** any duplicates so real files exist in exactly one place.
5. **Fix spec conformance** (checklist below).
6. **Validate**, update the README, **publish**.

## Spec-conformance checklist (either flow)

- [ ] Folder name **equals** `name:`; `name` lowercase `[a-z0-9-]`, ≤64 chars,
      no leading/trailing/double hyphens (rename `foo_bar` → `foo-bar` + the folder).
- [ ] Only spec top-level keys: `name`, `description`, `license`,
      `compatibility`, `metadata`, `allowed-tools`. Custom keys (notably
      `audience`) go under `metadata:`. No Claude-only keys (`when_to_use`,
      `argument-hint`, `paths`, `hooks`, …) in portable skills. Never `agent-version`.
- [ ] `allowed-tools`, if present, is a **space-separated string**, not a YAML list.
- [ ] `description` ≤ 1024 chars (what it does + when to use it); body < 500 lines
      (push detail to `references/`).
- [ ] Provenance keys (`github-repo`, `github-path`, `github-ref`,
      `github-pinned`, `github-tree-sha`) are **never** hand-authored — `gh skill
      install` writes them on the consumer's machine.

## Skills that should also run as subagents

A skill and a subagent are the same instructions in two runtimes; Claude Code
preloads a skill's full body into a subagent through the agent file's `skills:`
field. So a skill that does bulky or read-heavy work, needs a tool restriction or a
cheaper model, or already has a hand-written agent twin, **declares the twin in its
own frontmatter** and lets opsward render and check it (opsward ADR 0009):

```yaml
metadata:
  subagent: true              # optional: subagent-tools, subagent-model,
                              # subagent-reply-lines, subagent-name
```

These keys are spec-legal (`metadata` takes arbitrary string pairs) and every other
host ignores them, so the skill stays portable. `opsward generate --write` emits
`.claude/agents/<name>.md`; `opsward maintain` reports a twin that is missing, stale
or hand-written. Guideline skills stay inline only; a skill that is *only* ever
delegated may use Claude's `context: fork` instead. The **opsward-subagents** skill
applies the criterion to a repo.

## Distribution

- **Primary:** `gh skill install <owner>/<repo> <name> --agent <host>` — works
  for every agent host; supports pinning (`@vX.Y.Z` / `--pin <sha>`) and
  `gh skill update`.
- **Pip-shipped packages additionally** deliver skills inside the wheel
  (`{pkg}/data/skills/`); document the offline link step too.
- Always `gh skill preview` third-party skills before installing (not verified by GitHub).
- **claude.ai and the desktop app** take a skill as a zip whose top level is the skill
  folder (`my-skill/SKILL.md`, folder name = `name`). As of Dec 2026 a person installs it
  through **Plugins** in the sidebar (or Customize → Plugins, or claude.ai/plugins) →
  **Add** → **Upload plugin**; it then shows under "Your plugins" (check its toggle). Code
  execution must be on (Settings → Capabilities → "Create and edit files"). In a chat the
  skill is called by typing **/** and picking it, or loads by itself when the request
  matches its description; it is **not** in the chat's **+** menu. The older path "Settings → Capabilities → Skills → upload" no longer
  exists and sent a user looking for a button that isn't there. **This UI moves: before
  writing install steps for a person, check Anthropic's current article
  ([Use skills in Claude](https://support.claude.com/en/articles/12512180-use-skills-in-claude))
  rather than writing them from memory.**

## Related skills

- **wads-skillify** — wads-fleet repo-improvement entry; **defers to this skill**
  for layout & compliance, adds the wads assessment baseline + dispatch.
- **skill-enable** — pip package-data wiring + audience classification.
- **skill-build** / **skill-creator** — author skill content.
- **skill-docs** — README "Skills" section.
- **skill-sync** — keep skill content in sync with the code it documents.
- **opsward-subagents** — which skills should also run as subagents; generates
  and checks the twins (in the `opsward` package).

Full `gh skill` surface and Agent Skills spec:
`references/canonical-layout-and-distribution.md`.
