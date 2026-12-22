# About this build

This documentation was built on **2026-12-22 07:35 UTC** from commit 4fe2509 on branch master, for **skill 0.1.44** (from pyproject.toml).

#### WARNING
The documentation and the package may be misaligned:

- The documented version (0.1.44) is behind the latest release on PyPI (0.1.45): `pip install skill` gives newer code than these docs describe.

## Source

|                     |                                          |
|---------------------|------------------------------------------|
| Commit              | 4fe2509c8fa9cbd18733556cbdad6f594572d285 |
| Branch              | master                                   |
| Tags at this commit | none                                     |
| Working tree        | clean                                    |
| Remote              | https://github.com/addaix/skill          |

## Continuous integration

|              |                                                                               |
|--------------|-------------------------------------------------------------------------------|
| Repository   | addaix/skill                                                                  |
| Run          | 51001397261                                                                   |
| Ref          | refs/heads/master                                                             |
| Event commit | 4fe2509c8fa9cbd18733556cbdad6f594572d285 (in the history of the built commit) |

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

Latest release: 0.1.45, newer than the documented version (0.1.44).

## Reproduce

```bash
git clone https://github.com/addaix/skill && cd skill
git checkout 4fe2509c8fa9cbd18733556cbdad6f594572d285
pip install "epythet==0.2.26"
epythet quickstart . --ignore tests/ scrap/ examples/
```

The same data, for machines: build_info.json (schema version 1).
