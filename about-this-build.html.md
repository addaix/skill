# About this build

This documentation was built on **2026-12-24 07:05 UTC** from commit e3044af on branch master, for **skill 0.1.47** (from pyproject.toml).

#### WARNING
The documentation and the package may be misaligned:

- The documented version (0.1.47) is behind the latest release on PyPI (0.1.48): `pip install skill` gives newer code than these docs describe.

## Source

|                     |                                          |
|---------------------|------------------------------------------|
| Commit              | e3044af1f10c7ca6eb6b728d32be623c6541002f |
| Branch              | master                                   |
| Tags at this commit | none                                     |
| Working tree        | clean                                    |
| Remote              | https://github.com/addaix/skill          |

## Continuous integration

|              |                                                                               |
|--------------|-------------------------------------------------------------------------------|
| Repository   | addaix/skill                                                                  |
| Run          | 51532214105                                                                   |
| Ref          | refs/heads/master                                                             |
| Event commit | e3044af1f10c7ca6eb6b728d32be623c6541002f (in the history of the built commit) |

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

Latest release: 0.1.48, newer than the documented version (0.1.47).

## Reproduce

```bash
git clone https://github.com/addaix/skill && cd skill
git checkout e3044af1f10c7ca6eb6b728d32be623c6541002f
pip install "epythet==0.2.32"
epythet quickstart . --ignore tests/ scrap/ examples/
```

The same data, for machines: build_info.json (schema version 1).
