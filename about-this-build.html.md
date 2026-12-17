# About this build

This documentation was built on **2026-12-17 14:03 UTC** from commit c0d8411 on branch master, for **skill 0.1.35** (from pyproject.toml).

#### WARNING
The documentation and the package may be misaligned:

- The documented version (0.1.35) is behind the latest release on PyPI (0.1.36): `pip install skill` gives newer code than these docs describe.

## Source

|                     |                                          |
|---------------------|------------------------------------------|
| Commit              | c0d8411d75f32157597d494788af9a8c7895ad30 |
| Branch              | master                                   |
| Tags at this commit | none                                     |
| Working tree        | clean                                    |
| Remote              | https://github.com/addaix/skill          |

## Continuous integration

|              |                                                                               |
|--------------|-------------------------------------------------------------------------------|
| Repository   | addaix/skill                                                                  |
| Run          | 50070336274                                                                   |
| Ref          | refs/heads/master                                                             |
| Event commit | c0d8411d75f32157597d494788af9a8c7895ad30 (in the history of the built commit) |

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

Latest release: 0.1.36, newer than the documented version (0.1.35).

## Reproduce

```bash
git clone https://github.com/addaix/skill && cd skill
git checkout c0d8411d75f32157597d494788af9a8c7895ad30
pip install "epythet==0.2.26"
epythet quickstart . --ignore tests/ scrap/ examples/
```

The same data, for machines: build_info.json (schema version 1).
