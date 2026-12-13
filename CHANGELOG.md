# Changelog

Each schema version is a separate file that never changes once released. Dates are release dates.

## task 0.5.0 (unreleased)

Two optional criterion fields; a 0.4.0 spec stays valid once `check_with_artifacts` is renamed
and its `$schema` and `schema_version` are changed.

- `acceptance_criteria[].check_with_artifacts` is renamed `check_with_std_ref`, with the same shape
  (1 to 10 unique names, lowercase letters, digits and hyphens). It names the repository's standard
  references: fixed outputs the factory builds from the tested commit, the same in every pull
  request, for known cases. The old name is not accepted in 0.5.0; 0.4.0 stays as it was.
- `acceptance_criteria[].check_with_example`: what a change example for this criterion must show
  (1 to 300 printable characters, no line breaks). The implementer writes the example for exactly
  this case and the factory runs it; the repository's factory config must enable examples, tools
  check it. It may sit next to `check_with_std_ref` and never replaces `verified_by`.

## task 0.4.0 (2026-12-13)

One optional addition; a 0.3.0 spec stays valid with only its `$schema` and `schema_version`
changed.

- `acceptance_criteria[].check_with_artifacts`: the artifacts from the repository's factory config
  that checking a criterion needs (1 to 10 unique names, lowercase letters, digits and hyphens). The
  factory builds them from the tested commit and gives them to the implementer and the code
  reviewer; Markdown ones are also posted on the pull request. Each name must match an artifact in
  the config; tools check it. Unlike `needs` and `output`, it names a file the factory builds so the
  result can be seen.

## task 0.3.0 (2026-12-12)

Three optional additions; a 0.2.0 spec stays valid with only its `$schema` and `schema_version`
changed.

- `outputs`: what the change produces that someone or something reads. Each entry has a `name`, who
  consumes it (`consumed_by`: a non-empty array of unique values from `human_rendered`, `agent`,
  `own_tool`, `published`) and a `detail`. Names are unique within the spec; tools check it. It is on the
  spec, not on `interface`, because a change without an interface entry can still change an output.
- `acceptance_criteria[].output`: the name of the output a criterion is about.
- `acceptance_criteria[].needs`: what checking a criterion needs beyond the repository's own test
  setup (`test_dependency`, `network_host`, `renderer`, `browser`, `maintainer`). Each need has a
  `kind`, a prose `detail` and a `name`, the exact value a tool compares: required for
  `test_dependency` (the package name as under `dependencies`) and `network_host` (a bare hostname,
  no scheme, port or path), optional for the other kinds.

A `decided` entry may now also apply a factory standards file for an output kind, with that file as
its reason.

## task 0.2.0 (2026-12-11)

`decisions` replaces `assumptions` and `clarifications`. Each entry has an id `D-n`, the point
decided, the interface names and acceptance-criterion ids it affects, and a kind:

- `needs_human`: only the maintainer can decide it. It carries why it matters, 2 to 5 options and a
  recommendation; once settled, the chosen option, an optional note and the source (`issue`, with
  the issue sentence it rests on, or `maintainer`).
- `decided`: a choice the spec agent made within what the brief already states, with the reason.

The answer fields are allowed on `needs_human` entries only. Everything else is as in 0.1.0, which
stays valid and unchanged.

## task 0.1.0 (2026-12-09)

The repository is now `factory-tools` and the schema moved to `schemas/task/`; its `$id` and the
`$schema` value specs must use changed to the new URL before release.


First version of the task spec: problem, non-goals, assumptions, clarifications, bug details
(current, expected, unchanged behaviour), interface, change level, acceptance criteria with ids,
edge cases, affected files, dependencies, risk, size and documentation to update.
