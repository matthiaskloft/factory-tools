# Roadmap check

Checks a repository's `ROADMAP.md` against its GitHub issues: each `track:<name>` label has a
`` ## <Title> `track:<name>` `` section, every open issue with a track label is listed in it as
`- #<number> <reason>`, and closed issues move to `docs/roadmap-archive.md`. The exact format is
in the docstring of [`check_roadmap.py`](check_roadmap.py).

## Use it in a repository

`.github/workflows/roadmap.yml`, with `<sha>` a full commit SHA of this repository:

```yaml
name: Roadmap

on:
  issues:
    types: [opened, closed, reopened, labeled, unlabeled, transferred, deleted]
  pull_request:
    paths: [ROADMAP.md, docs/roadmap-archive.md]
  schedule:
    - cron: "17 5 * * *"
  workflow_dispatch:

permissions:
  contents: read
  issues: read

# One group per pull request, so open pull requests do not cancel each other's checks.
concurrency:
  group: roadmap-${{ github.event.pull_request.number || github.ref }}
  cancel-in-progress: true

jobs:
  check:
    runs-on: ubuntu-latest
    timeout-minutes: 5
    steps:
      - uses: matthiaskloft/factory-tools/actions/roadmap@<sha>
```

The action checks the repository out itself. It only reports: closed issues and missing ones are
fixed by running the script by hand from a checkout of this repository:

```bash
python actions/roadmap/check_roadmap.py --fix --root ../<repository> --repo <owner>/<repository>
```

Without a token or network the script skips with a warning, except in CI, where that is an error.
