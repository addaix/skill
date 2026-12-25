# skill.base

Core data model and SKILL.md parsing.

### Module Attributes

| [`KNOWN_FRONTMATTER_KEYS`](#skill.base.KNOWN_FRONTMATTER_KEYS)   | Top-level frontmatter keys `SkillMeta` models as named fields.   |
|---------------------------------------------------------------------------|------------------------------------------------------------------|

### Functions

| [`discover_resources`](#skill.base.discover_resources)(path)    | Scan a skill directory for bundled resource subdirectories.                             |
|------------------------------------------------------------------------------|-----------------------------------------------------------------------------------------|
| [`parse_frontmatter`](#skill.base.parse_frontmatter)(content)  | Parse YAML frontmatter delimited by `---` from markdown content.                        |
| [`parse_skill_md`](#skill.base.parse_skill_md)(content)     | Parse a SKILL.md string into (SkillMeta, body).                                         |
| [`render_frontmatter`](#skill.base.render_frontmatter)(meta)    | Render a dict as YAML frontmatter block.                                                |
| [`render_skill_md`](#skill.base.render_skill_md)(meta, body) | Render a SKILL.md string from meta and body.                                            |
| [`split_frontmatter`](#skill.base.split_frontmatter)(content)  | `(yaml_text, body)` of markdown that opens with a `---` frontmatter block, else `None`. |

### Classes

| [`Skill`](#skill.base.Skill)(meta, body[, resources, source_path])      | A fully parsed skill: frontmatter + body + resource manifest.   |
|---------------------------------------------------------------------------------------------------|-----------------------------------------------------------------|
| [`SkillInfo`](#skill.base.SkillInfo)(canonical_key, name, description, ...) | Lightweight metadata for search results (no body).              |
| [`SkillMeta`](#skill.base.SkillMeta)(name, description[, audience, ...])    | Parsed YAML frontmatter from a SKILL.md file.                   |

### skill.base.KNOWN_FRONTMATTER_KEYS *= frozenset({'allowed-tools', 'audience', 'compatibility', 'description', 'license', 'metadata', 'name'})*

Top-level frontmatter keys `SkillMeta` models as named fields. Anything else
is an unknown/namespaced key (e.g. another tool’s `coact:` block) and is kept
verbatim in [`SkillMeta.extra`](#skill.base.SkillMeta.extra) so it survives a parse→render round-trip.

### *class* skill.base.Skill(meta, body, resources=dict(), source_path=None)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

A fully parsed skill: frontmatter + body + resource manifest.

```pycon
>>> s = Skill(meta=SkillMeta(name='test', description='A test'), body='# Hello')
>>> s.meta.name
'test'
```

#### *classmethod* from_path(path)

Load a Skill from a directory containing SKILL.md.

`path` should be the skill directory (containing SKILL.md).

* **Return type:**
  [`Skill`](#skill.base.Skill)

#### *classmethod* from_string(content)

Parse a Skill from a SKILL.md string (no resource discovery).

```pycon
>>> s = Skill.from_string("---\nname: x\ndescription: y\n---\nbody")
>>> s.meta.name
'x'
```

* **Return type:**
  [`Skill`](#skill.base.Skill)

#### to_string()

Render this skill as a SKILL.md string.

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

#### write_to(path)

Write this skill to a directory, creating SKILL.md and resource dirs.

* **Return type:**
  [`None`](https://docs.python.org/3/builtins/constants.html#None)

### *class* skill.base.SkillInfo(canonical_key, name, description, source, url=None, owner=None, installed=False)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

Lightweight metadata for search results (no body).

```pycon
>>> si = SkillInfo(canonical_key='owner/test', name='test', description='A test', source='local')
>>> si.canonical_key
'owner/test'
```

#### *property* on_github *: [tuple](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[str](https://docs.python.org/3/builtins/stdtypes.html#str), [str](https://docs.python.org/3/builtins/stdtypes.html#str)] | [None](https://docs.python.org/3/builtins/constants.html#None)*

`(owner/repo, path of the SKILL.md)` of a skill whose `url` leads to its
folder or file on GitHub: the arguments of `skill.install_from_github()`. None
for any other url: elsewhere, a repository without saying which skill of it, a
skill that is the whole repository (which `gh skill` does not install), a branch
other than `main`, `master` or `HEAD`, or a name with unusual characters.

```pycon
>>> url = 'https://github.com/anthropics/skills/tree/main/skills/pdf'
>>> SkillInfo('anthropics/skills/pdf', 'PDF', '', 'awesome-list', url=url).on_github
('anthropics/skills', 'skills/pdf/SKILL.md')
>>> SkillInfo('a/x', 'x', '', 'composio', url='https://composio.dev/x').on_github
```

### *class* skill.base.SkillMeta(name, description, audience=None, license=None, compatibility=None, metadata=dict(), allowed_tools=list(), extra=dict())

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

Parsed YAML frontmatter from a SKILL.md file.

```pycon
>>> m = SkillMeta(name='test', description='A test skill')
>>> m.name
'test'
```

Unknown/namespaced top-level keys are preserved in [`extra`](#skill.base.SkillMeta.extra) and re-emitted
on render, so a tool’s additive frontmatter block isn’t silently dropped:

```pycon
>>> m = SkillMeta(name='t', description='d', extra={'coact': {'model': 'sonnet'}})
>>> m.to_dict()['coact']
{'model': 'sonnet'}
```

#### extra *: [dict](https://docs.python.org/3/builtins/stdtypes.html#dict)[[str](https://docs.python.org/3/builtins/stdtypes.html#str), [Any](https://docs.python.org/3/library/typing.html#typing.Any)]*

Unknown/namespaced top-level frontmatter keys, kept verbatim for round-trip.

#### to_dict()

Convert to a dict suitable for YAML frontmatter, omitting None values.

Named fields render first (stable order); preserved [`extra`](#skill.base.SkillMeta.extra) keys
follow, so namespaced blocks survive `parse_skill_md` → `render_skill_md`.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### skill.base.discover_resources(path)

Scan a skill directory for bundled resource subdirectories.

```pycon
>>> import tempfile
>>> with tempfile.TemporaryDirectory() as d:
...     p = Path(d)
...     (p / 'scripts').mkdir()
...     (p / 'scripts' / 'run.py').touch()
...     r = discover_resources(p)
...     r['scripts']
['run.py']
```

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]]

### skill.base.parse_frontmatter(content)

Parse YAML frontmatter delimited by `---` from markdown content.

```pycon
>>> meta, body = parse_frontmatter("---\nname: test\ndescription: A test\n---\n# Hello")
>>> meta['name']
'test'
>>> body.strip()
'# Hello'
>>> parse_frontmatter("no frontmatter here")
({}, 'no frontmatter here')
```

Raises `yaml.YAMLError`, and nothing else, for frontmatter that is not a YAML mapping.

* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict), [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]

### skill.base.parse_skill_md(content)

Parse a SKILL.md string into (SkillMeta, body).

```pycon
>>> meta, body = parse_skill_md("---\nname: foo\ndescription: bar\n---\nHello")
>>> meta.name
'foo'
>>> body
'Hello'
```

* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`SkillMeta`](#skill.base.SkillMeta), [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]

### skill.base.render_frontmatter(meta)

Render a dict as YAML frontmatter block.

```pycon
>>> print(render_frontmatter({'name': 'test', 'description': 'A test'}))
---
name: test
description: A test
---
```

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### skill.base.render_skill_md(meta, body)

Render a SKILL.md string from meta and body.

```pycon
>>> s = render_skill_md(SkillMeta(name='x', description='y'), 'Hello')
>>> 'name: x' in s and 'Hello' in s
True
```

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### skill.base.split_frontmatter(content)

`(yaml_text, body)` of markdown that opens with a `---` frontmatter block,
else `None`. The closing `---` must be a line of its own, so a value holding
`---` does not end the block (addaix/skill#35).

```pycon
>>> split_frontmatter("---\ndescription: a --- b\nname: x\n---\nbody")
('description: a --- b\nname: x\n', 'body')
>>> split_frontmatter("no frontmatter") is None
True
```

* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)] | [`None`](https://docs.python.org/3/builtins/constants.html#None)
