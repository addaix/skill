# skill.tree

The files of a skill folder and one digest over them, for whoever copies skills.

`skill.install` recognises its own copies by this digest, and `skill.layer` tells by it
whether a core changed since a layer was rendered. Both leave out the noise a build leaves
out (`skill.wheel.NEVER_SHIPPED_FILES`, `skill.wheel.NEVER_SHIPPED_DIRS`).

### Functions

| [`file_digest`](#skill.tree.file_digest)(path)   | The SHA-256 of a file's bytes, in hexadecimal.                                                                                                                  |
|----------------------------------------------------------------------|-----------------------------------------------------------------------------------------------------------------------------------------------------------------|
| [`files_digest`](#skill.tree.files_digest)(files) | One digest over files and their relative paths ([`tree_files()`](#skill.tree.tree_files) gives them).                                      |
| [`tree_files`](#skill.tree.tree_files)(root)    | `{relative path: path}` of the files under `root`, without the noise a build leaves out (`.DS_Store`, `__pycache__`, `.pyc`...) and without the install marker. |

### skill.tree.file_digest(path)

The SHA-256 of a file’s bytes, in hexadecimal.

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### skill.tree.files_digest(files)

One digest over files and their relative paths ([`tree_files()`](#skill.tree.tree_files) gives them).

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### skill.tree.tree_files(root)

`{relative path: path}` of the files under `root`, without the noise a build
leaves out (`.DS_Store`, `__pycache__`, `.pyc`…) and without the install marker.
Linked folders are not followed (a copy holds real folders where the source may
hold links: such a copy is told apart by its marker, not by comparison).

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`Path`](https://docs.python.org/3/library/pathlib.html#pathlib.Path)]
