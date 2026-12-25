# About this build

This documentation was built on **2026-12-25 04:11 UTC** from commit a296bcc on branch master, for **skill 0.1.54** (from pyproject.toml).

#### WARNING
The documentation and the package may be misaligned:

- The documented version (0.1.54) is behind the latest release on PyPI (0.1.55): `pip install skill` gives newer code than these docs describe.

## Source

|                     |                                          |
|---------------------|------------------------------------------|
| Commit              | a296bcc944a9e903f958698c7b1752e208ee8614 |
| Branch              | master                                   |
| Tags at this commit | none                                     |
| Working tree        | clean                                    |
| Remote              | https://github.com/addaix/skill          |

## Continuous integration

|              |                                                                               |
|--------------|-------------------------------------------------------------------------------|
| Repository   | addaix/skill                                                                  |
| Run          | 51722241188                                                                   |
| Ref          | refs/heads/master                                                             |
| Event commit | a296bcc944a9e903f958698c7b1752e208ee8614 (in the history of the built commit) |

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

Latest release: 0.1.55, newer than the documented version (0.1.54).

## Reproduce

```bash
git clone https://github.com/addaix/skill && cd skill
git checkout a296bcc944a9e903f958698c7b1752e208ee8614
pip install "epythet==0.2.32"
epythet quickstart . --ignore tests/ scrap/ examples/
```

The same data, for machines: build_info.json (schema version 1).
