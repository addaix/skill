# About this build

This documentation was built on **2026-12-25 04:24 UTC** from commit 5bd9f33 on branch master, for **skill 0.1.56** (from pyproject.toml).

#### WARNING
The documentation and the package may be misaligned:

- The documented version (0.1.56) is behind the latest release on PyPI (0.1.57): `pip install skill` gives newer code than these docs describe.

## Source

|                     |                                          |
|---------------------|------------------------------------------|
| Commit              | 5bd9f332034bddc742469f938c27cdca0b4644ef |
| Branch              | master                                   |
| Tags at this commit | none                                     |
| Working tree        | clean                                    |
| Remote              | https://github.com/addaix/skill          |

## Continuous integration

|              |                                                                               |
|--------------|-------------------------------------------------------------------------------|
| Repository   | addaix/skill                                                                  |
| Run          | 51723898608                                                                   |
| Ref          | refs/heads/master                                                             |
| Event commit | 5bd9f332034bddc742469f938c27cdca0b4644ef (in the history of the built commit) |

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

Latest release: 0.1.57, newer than the documented version (0.1.56).

## Reproduce

```bash
git clone https://github.com/addaix/skill && cd skill
git checkout 5bd9f332034bddc742469f938c27cdca0b4644ef
pip install "epythet==0.2.32"
epythet quickstart . --ignore tests/ scrap/ examples/
```

The same data, for machines: build_info.json (schema version 1).
