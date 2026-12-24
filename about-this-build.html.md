# About this build

This documentation was built on **2026-12-24 13:24 UTC** from commit a0d2b15 on branch master, for **skill 0.1.51** (from pyproject.toml).

#### WARNING
The documentation and the package may be misaligned:

- The documented version (0.1.51) is behind the latest release on PyPI (0.1.52): `pip install skill` gives newer code than these docs describe.

## Source

|                     |                                          |
|---------------------|------------------------------------------|
| Commit              | a0d2b15d45e0746a181b29dc919445f9365cbb5c |
| Branch              | master                                   |
| Tags at this commit | none                                     |
| Working tree        | clean                                    |
| Remote              | https://github.com/addaix/skill          |

## Continuous integration

|              |                                                                               |
|--------------|-------------------------------------------------------------------------------|
| Repository   | addaix/skill                                                                  |
| Run          | 51593977275                                                                   |
| Ref          | refs/heads/master                                                             |
| Event commit | a0d2b15d45e0746a181b29dc919445f9365cbb5c (in the history of the built commit) |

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

Latest release: 0.1.52, newer than the documented version (0.1.51).

## Reproduce

```bash
git clone https://github.com/addaix/skill && cd skill
git checkout a0d2b15d45e0746a181b29dc919445f9365cbb5c
pip install "epythet==0.2.32"
epythet quickstart . --ignore tests/ scrap/ examples/
```

The same data, for machines: build_info.json (schema version 1).
