# About this build

This documentation was built on **2026-12-22 05:50 UTC** from commit 96977fb on branch master, for **skill 0.1.42** (from pyproject.toml).

#### WARNING
The documentation and the package may be misaligned:

- The documented version (0.1.42) is behind the latest release on PyPI (0.1.43): `pip install skill` gives newer code than these docs describe.

## Source

|                     |                                          |
|---------------------|------------------------------------------|
| Commit              | 96977fb219a1cbda124051e8547433dc12994d77 |
| Branch              | master                                   |
| Tags at this commit | none                                     |
| Working tree        | clean                                    |
| Remote              | https://github.com/addaix/skill          |

## Continuous integration

|              |                                                                               |
|--------------|-------------------------------------------------------------------------------|
| Repository   | addaix/skill                                                                  |
| Run          | 50984361863                                                                   |
| Ref          | refs/heads/master                                                             |
| Event commit | 96977fb219a1cbda124051e8547433dc12994d77 (in the history of the built commit) |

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

Latest release: 0.1.43, newer than the documented version (0.1.42).

## Reproduce

```bash
git clone https://github.com/addaix/skill && cd skill
git checkout 96977fb219a1cbda124051e8547433dc12994d77
pip install "epythet==0.2.26"
epythet quickstart . --ignore tests/ scrap/ examples/
```

The same data, for machines: build_info.json (schema version 1).
