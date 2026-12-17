# About this build

This documentation was built on **2026-12-17 14:20 UTC** from commit 8928984 on branch master, for **skill 0.1.36** (from pyproject.toml).

#### WARNING
The documentation and the package may be misaligned:

- The documented version (0.1.36) is behind the latest release on PyPI (0.1.37): `pip install skill` gives newer code than these docs describe.

## Source

|                     |                                          |
|---------------------|------------------------------------------|
| Commit              | 8928984fc64aeacc65cbbd6d445abe2fec314879 |
| Branch              | master                                   |
| Tags at this commit | none                                     |
| Working tree        | clean                                    |
| Remote              | https://github.com/addaix/skill          |

## Continuous integration

|              |                                                                               |
|--------------|-------------------------------------------------------------------------------|
| Repository   | addaix/skill                                                                  |
| Run          | 50073902342                                                                   |
| Ref          | refs/heads/master                                                             |
| Event commit | 8928984fc64aeacc65cbbd6d445abe2fec314879 (in the history of the built commit) |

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

Latest release: 0.1.37, newer than the documented version (0.1.36).

## Reproduce

```bash
git clone https://github.com/addaix/skill && cd skill
git checkout 8928984fc64aeacc65cbbd6d445abe2fec314879
pip install "epythet==0.2.26"
epythet quickstart . --ignore tests/ scrap/ examples/
```

The same data, for machines: build_info.json (schema version 1).
