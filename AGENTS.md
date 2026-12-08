# Agent instructions

`CLAUDE.md` is a symlink to this file.

- This repository is public. It holds what the software factory shares with other repositories:
  versioned JSON schemas in `schemas/` and GitHub Actions they call in `actions/`. `tools/` holds
  this repository's own checks.
- Released schema files (listed in `schemas/RELEASED.json`) never change. A schema change is a new
  version: a new file `schemas/<kind>/<version>.json` with `$id` set to its URL, a matching example
  in `schemas/examples/`, a CHANGELOG entry, and, on release, its hash in `schemas/RELEASED.json`.
- Before every commit: `python tools/check_schemas.py`.
- Examples use invented data only: no real paths, names, email addresses or private content.
- Never create or move a tag without the maintainer's approval.
