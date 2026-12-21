# About this build

This documentation was built on **2026-12-21 20:41 UTC** from commit 2144b46 on branch master, for **skill 0.1.39** (from pyproject.toml).

#### NOTE
Nothing suggests a mismatch: the tree was clean at the commit above, and the documented version is the one on PyPI.

## Source

|                     |                                          |
|---------------------|------------------------------------------|
| Commit              | 2144b46229479f2adc0b4bfe6934f4a32306a5bb |
| Branch              | master                                   |
| Tags at this commit | none                                     |
| Working tree        | clean                                    |
| Remote              | https://github.com/addaix/skill          |

## Continuous integration

|              |                                                                               |
|--------------|-------------------------------------------------------------------------------|
| Repository   | addaix/skill                                                                  |
| Run          | 50893972236                                                                   |
| Ref          | refs/heads/master                                                             |
| Event commit | 2144b46229479f2adc0b4bfe6934f4a32306a5bb (in the history of the built commit) |

## Tools

|          |         |
|----------|---------|
| epythet  | 0.2.26  |
| Sphinx   | 9.1.1   |
| docutils | 0.22.4  |
| Python   | 3.12.16 |

## Configuration as resolved

|               |                                         |
|---------------|-----------------------------------------|
| theme         | auto (Sphinx theme sphinxawesome_theme) |
| accent        | #006c71                                 |
| api_generator | autosummary                             |
| ignore        | tests/, scrap/, examples/               |
| agent_outputs | true                                    |
| aggregates    | md                                      |
| ai_artifacts  | true                                    |

## Package on PyPI

Latest release: 0.1.39, the same as the documented version.

## Reproduce

```bash
git clone https://github.com/addaix/skill && cd skill
git checkout 2144b46229479f2adc0b4bfe6934f4a32306a5bb
pip install "epythet==0.2.26"
epythet quickstart . --ignore tests/ scrap/ examples/
```

The same data, for machines: build_info.json (schema version 1).
