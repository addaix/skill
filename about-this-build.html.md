# About this build

This documentation was built on **2026-12-22 05:17 UTC** from commit 9d9589d on branch master, for **skill 0.1.41** (from pyproject.toml).

#### WARNING
The documentation and the package may be misaligned:

- The documented version (0.1.41) is behind the latest release on PyPI (0.1.42): `pip install skill` gives newer code than these docs describe.

## Source

|                     |                                          |
|---------------------|------------------------------------------|
| Commit              | 9d9589db793f66c360aaef14b7773aee5906ff35 |
| Branch              | master                                   |
| Tags at this commit | none                                     |
| Working tree        | clean                                    |
| Remote              | https://github.com/addaix/skill          |

## Continuous integration

|              |                                                                               |
|--------------|-------------------------------------------------------------------------------|
| Repository   | addaix/skill                                                                  |
| Run          | 50979234106                                                                   |
| Ref          | refs/heads/master                                                             |
| Event commit | 9d9589db793f66c360aaef14b7773aee5906ff35 (in the history of the built commit) |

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

Latest release: 0.1.42, newer than the documented version (0.1.41).

## Reproduce

```bash
git clone https://github.com/addaix/skill && cd skill
git checkout 9d9589db793f66c360aaef14b7773aee5906ff35
pip install "epythet==0.2.26"
epythet quickstart . --ignore tests/ scrap/ examples/
```

The same data, for machines: build_info.json (schema version 1).
