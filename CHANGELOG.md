# Changelog

Each schema version is a separate file that never changes once released. Dates are release dates.

## task 0.2.0 (unreleased)

`decisions` replaces `assumptions` and `clarifications`. Each entry has an id `D-n`, the point
decided, the interface names and acceptance-criterion ids it affects, and a kind:

- `needs_human`: only the maintainer can decide it. It carries why it matters, 2 to 5 options and a
  recommendation; once settled, the chosen option, an optional note and the source (`issue`, with
  the issue sentence it rests on, or `maintainer`).
- `decided`: a choice the spec agent made within what the brief already states, with the reason.

The answer fields are allowed on `needs_human` entries only. Everything else is as in 0.1.0, which
stays valid and unchanged. Not listed in `schemas/RELEASED.json` until its first real run.

## task 0.1.0 (2026-12-09)

The repository is now `factory-tools` and the schema moved to `schemas/task/`; its `$id` and the
`$schema` value specs must use changed to the new URL before release.


First version of the task spec: problem, non-goals, assumptions, clarifications, bug details
(current, expected, unchanged behaviour), interface, change level, acceptance criteria with ids,
edge cases, affected files, dependencies, risk, size and documentation to update.
