# About this build

This documentation was built on **2026-12-24 12:24 UTC** from commit 4ddb3e6 on branch master, for **skill 0.1.49** (from pyproject.toml).

#### WARNING
The documentation and the package may be misaligned:

- The documented version (0.1.49) is behind the latest release on PyPI (0.1.50): `pip install skill` gives newer code than these docs describe.

## Source

|                     |                                          |
|---------------------|------------------------------------------|
| Commit              | 4ddb3e6760c4061643e78b591c3db3dee2336ead |
| Branch              | master                                   |
| Tags at this commit | none                                     |
| Working tree        | clean                                    |
| Remote              | https://github.com/addaix/skill          |

## Continuous integration

|              |                                                                               |
|--------------|-------------------------------------------------------------------------------|
| Repository   | addaix/skill                                                                  |
| Run          | 51584056066                                                                   |
| Ref          | refs/heads/master                                                             |
| Event commit | 4ddb3e6760c4061643e78b591c3db3dee2336ead (in the history of the built commit) |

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

Latest release: 0.1.50, newer than the documented version (0.1.49).

## Reproduce

```bash
git clone https://github.com/addaix/skill && cd skill
git checkout 4ddb3e6760c4061643e78b591c3db3dee2336ead
pip install "epythet==0.2.32"
epythet quickstart . --ignore tests/ scrap/ examples/
```

The same data, for machines: build_info.json (schema version 1).
