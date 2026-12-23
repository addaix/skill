# skill.create

### skill.create(name, `*`, description='', body='', owner='_local', store=None)

Create a new skill and store it locally; `FileExistsError` if the store has it.

```pycon
>>> import tempfile
>>> from pathlib import Path
>>> store = LocalSkillStore(root=Path(tempfile.mkdtemp()))
>>> s = create('my-skill', description='Does things', store=store)
>>> s.meta.name
'my-skill'
>>> '_local/my-skill' in store
True
>>> create('my-skill', store=store)
Traceback (most recent call last):
...
FileExistsError: _local/my-skill exists already; `skill show _local/my-skill` prints its folder: edit its SKILL.md there, or move the folder away
```

* **Return type:**
  [`Skill`](skill.base.html.md#skill.base.Skill)
