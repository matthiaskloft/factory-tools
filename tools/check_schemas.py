"""Check the schemas: valid JSON Schema, examples valid, released files unchanged.

    python tools/check_schemas.py

Released versions are listed with their SHA-256 in schemas/RELEASED.json and must never change; a change
to a released schema is a new version in a new file.
"""

from __future__ import annotations

import hashlib
import json
import pathlib
import sys

import jsonschema

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCHEMAS = ROOT / "schemas"
URL = "https://raw.githubusercontent.com/matthiaskloft/factory-tools/main/{}"


def main() -> int:
    problems: list[str] = []
    released = json.loads((SCHEMAS / "RELEASED.json").read_text(encoding="utf-8"))
    for path, digest in released.items():
        file = SCHEMAS / path
        if not file.exists():
            problems.append(f"{path}: released but missing")
        elif hashlib.sha256(file.read_bytes()).hexdigest() != digest:
            problems.append(f"{path}: released files never change; add a new version instead")
    for file in sorted(SCHEMAS.glob("task/*.json")):
        path = file.relative_to(SCHEMAS).as_posix()
        schema = json.loads(file.read_text(encoding="utf-8"))
        try:
            jsonschema.Draft202012Validator.check_schema(schema)
        except jsonschema.SchemaError as exc:
            problems.append(f"{path}: not a valid JSON Schema: {exc.message}")
            continue
        url = URL.format("schemas/" + path)
        if schema.get("$id") != url:
            problems.append(f"{path}: $id must be {url}")
        example = SCHEMAS / "examples" / f"task-{file.stem}.json"
        if not example.exists():
            problems.append(f"{path}: needs an example at {example.relative_to(ROOT).as_posix()}")
            continue
        errors = list(jsonschema.Draft202012Validator(schema).iter_errors(
            json.loads(example.read_text(encoding="utf-8"))))
        problems += [f"{example.name}: {e.message}" for e in errors]
    for p in problems:
        print(p, file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
