# About this build

This documentation was built on **2026-12-24 12:34 UTC** from commit d55300c on branch master, for **skill 0.1.50** (from pyproject.toml).

#### WARNING
The documentation and the package may be misaligned:

- The documented version (0.1.50) is behind the latest release on PyPI (0.1.51): `pip install skill` gives newer code than these docs describe.

## Source

|                     |                                          |
|---------------------|------------------------------------------|
| Commit              | d55300cdb9a8b1c5a585a4319a2cfd6cd43c51e7 |
| Branch              | master                                   |
| Tags at this commit | none                                     |
| Working tree        | clean                                    |
| Remote              | https://github.com/addaix/skill          |

## Continuous integration

|              |                                                                               |
|--------------|-------------------------------------------------------------------------------|
| Repository   | addaix/skill                                                                  |
| Run          | 51585845243                                                                   |
| Ref          | refs/heads/master                                                             |
| Event commit | d55300cdb9a8b1c5a585a4319a2cfd6cd43c51e7 (in the history of the built commit) |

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

Latest release: 0.1.51, newer than the documented version (0.1.50).

## Reproduce

```bash
git clone https://github.com/addaix/skill && cd skill
git checkout d55300cdb9a8b1c5a585a4319a2cfd6cd43c51e7
pip install "epythet==0.2.32"
epythet quickstart . --ignore tests/ scrap/ examples/
```

The same data, for machines: build_info.json (schema version 1).
