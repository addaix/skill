# About this build

This documentation was built on **2026-12-22 05:56 UTC** from commit 0837ce3 on branch master, for **skill 0.1.43** (from pyproject.toml).

#### WARNING
The documentation and the package may be misaligned:

- The documented version (0.1.43) is behind the latest release on PyPI (0.1.44): `pip install skill` gives newer code than these docs describe.

## Source

|                     |                                          |
|---------------------|------------------------------------------|
| Commit              | 0837ce3a2d26d0394ac94f4626ecb1ce6e14cf0f |
| Branch              | master                                   |
| Tags at this commit | none                                     |
| Working tree        | clean                                    |
| Remote              | https://github.com/addaix/skill          |

## Continuous integration

|              |                                                                               |
|--------------|-------------------------------------------------------------------------------|
| Repository   | addaix/skill                                                                  |
| Run          | 50985295484                                                                   |
| Ref          | refs/heads/master                                                             |
| Event commit | 0837ce3a2d26d0394ac94f4626ecb1ce6e14cf0f (in the history of the built commit) |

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

Latest release: 0.1.44, newer than the documented version (0.1.43).

## Reproduce

```bash
git clone https://github.com/addaix/skill && cd skill
git checkout 0837ce3a2d26d0394ac94f4626ecb1ce6e14cf0f
pip install "epythet==0.2.26"
epythet quickstart . --ignore tests/ scrap/ examples/
```

The same data, for machines: build_info.json (schema version 1).
