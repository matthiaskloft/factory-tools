# factory-tools

Public pieces of an agent-driven development workflow, shared by the repositories it works in:

| Folder | Holds |
|---|---|
| [`schemas/`](schemas/) | Versioned JSON schemas; released files never change |
| `actions/` | GitHub Actions other repositories call, pinned by commit SHA: `roadmap` checks ROADMAP.md against the issues, `housekeeping` removes the factory's labels from closed issues |
| [`tools/`](tools/) | This repository's own checks |

Formerly `factory-schemas`.

## Task spec schema

JSON Schema for the task specs written by the workflow and approved by a person before
implementation. Each spec lives in the repository it changes, at
`specs/<issue>-<slug>/task.json`, and names the schema it follows in its `$schema` field.

| Version | File | URL |
|---|---|---|
| task 0.5.0 (released 2026-12-18) | [`schemas/task/0.5.0.json`](schemas/task/0.5.0.json) | `https://raw.githubusercontent.com/matthiaskloft/factory-tools/main/schemas/task/0.5.0.json` |
| task 0.4.0 (released 2026-12-13) | [`schemas/task/0.4.0.json`](schemas/task/0.4.0.json) | `https://raw.githubusercontent.com/matthiaskloft/factory-tools/main/schemas/task/0.4.0.json` |
| task 0.3.0 (released 2026-12-12) | [`schemas/task/0.3.0.json`](schemas/task/0.3.0.json) | `https://raw.githubusercontent.com/matthiaskloft/factory-tools/main/schemas/task/0.3.0.json` |
| task 0.2.0 (released 2026-12-11) | [`schemas/task/0.2.0.json`](schemas/task/0.2.0.json) | `https://raw.githubusercontent.com/matthiaskloft/factory-tools/main/schemas/task/0.2.0.json` |
| task 0.1.0 (released 2026-12-09) | [`schemas/task/0.1.0.json`](schemas/task/0.1.0.json) | `https://raw.githubusercontent.com/matthiaskloft/factory-tools/main/schemas/task/0.1.0.json` |

An example spec per version is in [`schemas/examples/`](schemas/examples/). Version 0.2.0 replaces
0.1.0's assumptions and clarifications with decisions. Version 0.3.0 adds outputs and what a
criterion's check needs. Version 0.4.0 adds the factory artifacts a criterion's check needs.
Version 0.5.0 renames them standard references and adds change examples.

### What a task spec holds

One pull-request-sized change: the problem and what is out of scope; the decisions it rests on
(0.1.0: assumptions made without asking and the answers to questions that were asked). In 0.2.0 a
decision is either `needs_human`, with options, a recommendation and later the answer, or `decided`,
a choice made within what the issue already states; for bug fixes the current, expected and
unchanged behaviour; the public interface that changes; the change level (from 0, no code change,
to 6, a new dependency or breaking change); numbered acceptance criteria and how each is verified;
edge cases; the files to create, modify or delete; dependency changes; risk; size; and the
documentation to update.

A spec is never edited after approval. A changed requirement is a new spec, which may name the one
it `supersedes`. Specs contain no source quotes, private data or literature citations.

### Versions

- A released version is a file that never changes. [`schemas/RELEASED.json`](schemas/RELEASED.json)
  lists the SHA-256 of every released file, and CI fails if one changes.
- A change to the schema is a new version in a new file, so specs written against an older version
  stay valid.
- Tools that use the schema keep a pinned copy and verify it against these hashes.

## Licence

[MIT](LICENSE).
