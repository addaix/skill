# About this build

This documentation was built on **2026-12-24 13:33 UTC** from commit 1c2f077 on branch master, for **skill 0.1.53** (from pyproject.toml).

#### NOTE
Nothing suggests a mismatch: the tree was clean at the commit above, and the documented version is the one on PyPI.

## Source

|                     |                                          |
|---------------------|------------------------------------------|
| Commit              | 1c2f077b28c0b539efab33d558e2fe46dd47322c |
| Branch              | master                                   |
| Tags at this commit | 0.1.53                                   |
| Working tree        | clean                                    |
| Remote              | https://github.com/addaix/skill          |

## Continuous integration

|              |                                                                               |
|--------------|-------------------------------------------------------------------------------|
| Repository   | addaix/skill                                                                  |
| Run          | 51595449947                                                                   |
| Ref          | refs/heads/master                                                             |
| Event commit | 729da8d843ebb51b337d0bafae524dd917ec9555 (in the history of the built commit) |

## Tools

|          |         |
|----------|---------|
| epythet  | 0.2.32  |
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

Latest release: 0.1.53, the same as the documented version.

## Reproduce

```bash
git clone https://github.com/addaix/skill && cd skill
git checkout 1c2f077b28c0b539efab33d558e2fe46dd47322c
pip install "epythet==0.2.32"
epythet quickstart . --ignore tests/ scrap/ examples/
```

The same data, for machines: build_info.json (schema version 1).
