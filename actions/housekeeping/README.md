# Factory housekeeping

Removes the labels the software factory leaves on a closed issue, so nobody has to remember to:

- **Approval labels.** Each `factory:approve-*` label whose description is exactly the factory's
  `Approves spec <16 hex digits> of #<N>` and whose issue `N` is closed is deleted from the
  repository. A label with any other description is never touched. The approval label of an open
  issue is left to the factory's `tidy` command, which knows the maintainer and the spec.
- **Status labels.** `factory:spec-ready`, `factory:needs-input`, `factory:in-review`,
  `factory:needs-human` and `factory:blocked-limits` are removed from closed issues. The labels
  stay in the repository, and `factory` stays on the issue as the record.

It works from the repository's labels and closed issues, so it does the same on an issue closing,
on the daily schedule (which also cleans what a failed run left) and by hand. Only `factory:`
labels are touched. The job summary lists what it did; nothing is posted, pushed, merged or
closed. It needs no checkout and no secret beyond the job's token.

An issue is read again just before each write, and one that was reopened is skipped. A reopen in
the second between that read and the write still loses its label. An issue reopened later has
already lost its approval label, which is deleted while the issue is closed; the factory's
implement stage refuses without it until the spec is posted again.

## Use it in a repository

`.github/workflows/factory-housekeeping.yml`, with `<sha>` a full commit SHA of this repository:

```yaml
name: Factory housekeeping

on:
  issues:
    types: [closed]
  schedule:
    - cron: "41 4 * * *"
  workflow_dispatch:

permissions:
  issues: write

concurrency:
  group: factory-housekeeping
  cancel-in-progress: false

jobs:
  labels:
    runs-on: ubuntu-latest
    timeout-minutes: 5
    steps:
      - uses: matthiaskloft/factory-tools/actions/housekeeping@<sha>
```

`issues` events run the workflow file on the default branch with the repository's token, so pull
requests from forks and pull requests that edit the workflow do not matter. GitHub disables
scheduled workflows in a public repository after 60 days without activity; the issue trigger
still works then.

To see what it would do without changing anything, run the script by hand:

```bash
GITHUB_TOKEN=$(gh auth token) python actions/housekeeping/housekeeping.py --dry-run --repo <owner>/<repository>
```

The label rules also live in the software factory (`approve_label_issue` and the `factory:`
labels in `tools/factory_run.py`); `tests/test_housekeeping.py` pins this copy to them.
