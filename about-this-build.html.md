# About this build

This documentation was built on **2026-12-19 12:01 UTC** from commit 21c03b4 on branch master, for **skill 0.1.37** (from pyproject.toml).

#### WARNING
The documentation and the package may be misaligned:

- The documented version (0.1.37) is behind the latest release on PyPI (0.1.38): `pip install skill` gives newer code than these docs describe.

## Source

|                     |                                          |
|---------------------|------------------------------------------|
| Commit              | 21c03b445585f28b094d0b4b7c4c3b3ec652389d |
| Branch              | master                                   |
| Tags at this commit | none                                     |
| Working tree        | clean                                    |
| Remote              | https://github.com/addaix/skill          |

## Continuous integration

|              |                                                                               |
|--------------|-------------------------------------------------------------------------------|
| Repository   | addaix/skill                                                                  |
| Run          | 50484609129                                                                   |
| Ref          | refs/heads/master                                                             |
| Event commit | 21c03b445585f28b094d0b4b7c4c3b3ec652389d (in the history of the built commit) |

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

Latest release: 0.1.38, newer than the documented version (0.1.37).

## Reproduce

```bash
git clone https://github.com/addaix/skill && cd skill
git checkout 21c03b445585f28b094d0b4b7c4c3b3ec652389d
pip install "epythet==0.2.26"
epythet quickstart . --ignore tests/ scrap/ examples/
```

The same data, for machines: build_info.json (schema version 1).
