# About this build

This documentation was built on **2026-12-22 14:37 UTC** from commit ddbfe8c on branch master, for **skill 0.1.46** (from pyproject.toml).

#### WARNING
The documentation and the package may be misaligned:

- The documented version (0.1.46) is ahead of the latest release on PyPI (0.1.45): these docs describe unreleased code.

## Source

|                     |                                          |
|---------------------|------------------------------------------|
| Commit              | ddbfe8c896e32f0f5cb89631b8458554ef0787de |
| Branch              | master                                   |
| Tags at this commit | 0.1.46                                   |
| Working tree        | clean                                    |
| Remote              | https://github.com/addaix/skill          |

## Continuous integration

|              |                                                                               |
|--------------|-------------------------------------------------------------------------------|
| Repository   | addaix/skill                                                                  |
| Run          | 51083959033                                                                   |
| Ref          | refs/heads/master                                                             |
| Event commit | 86552ae2ef5929f9125a0a2d4f5e5fe6645ba1bb (in the history of the built commit) |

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

Latest release: 0.1.45, older than the documented version (0.1.46).

## Reproduce

```bash
git clone https://github.com/addaix/skill && cd skill
git checkout ddbfe8c896e32f0f5cb89631b8458554ef0787de
pip install "epythet==0.2.26"
epythet quickstart . --ignore tests/ scrap/ examples/
```

The same data, for machines: build_info.json (schema version 1).
