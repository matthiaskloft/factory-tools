"""Tests for schemas/task/0.4.0.json. Run with: python -m unittest discover -s tests"""

from __future__ import annotations

import copy
import json
import pathlib
import unittest

import jsonschema

SCHEMAS = pathlib.Path(__file__).resolve().parents[1] / "schemas"


def _load(path: str) -> dict:
    return json.loads((SCHEMAS / path).read_text(encoding="utf-8"))


class CheckWithArtifactsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.validator = jsonschema.Draft202012Validator(_load("task/0.4.0.json"))
        self.spec = _load("examples/task-0.4.0.json")
        self.criterion = next(
            c for c in self.spec["acceptance_criteria"] if "check_with_artifacts" in c
        )

    def valid(self, value: object) -> bool:
        spec = copy.deepcopy(self.spec)
        for c in spec["acceptance_criteria"]:
            if c["id"] == self.criterion["id"]:
                c["check_with_artifacts"] = value
        return self.validator.is_valid(spec)

    def test_example_is_valid(self) -> None:
        self.assertTrue(self.validator.is_valid(self.spec))

    def test_accepts_artifact_names(self) -> None:
        self.assertTrue(self.valid(["render-sample"]))
        self.assertTrue(self.valid(["render-sample", "render-sample-html", "a1"]))

    def test_field_is_optional(self) -> None:
        spec = copy.deepcopy(self.spec)
        for c in spec["acceptance_criteria"]:
            c.pop("check_with_artifacts", None)
        self.assertTrue(self.validator.is_valid(spec))

    def test_rejects_empty_list(self) -> None:
        self.assertFalse(self.valid([]))

    def test_rejects_more_than_ten(self) -> None:
        self.assertTrue(self.valid([f"a{i}" for i in range(10)]))
        self.assertFalse(self.valid([f"a{i}" for i in range(11)]))

    def test_rejects_duplicates(self) -> None:
        self.assertFalse(self.valid(["render-sample", "render-sample"]))

    def test_rejects_non_strings_and_non_list(self) -> None:
        self.assertFalse(self.valid([1]))
        self.assertFalse(self.valid([None]))
        self.assertFalse(self.valid("render-sample"))

    def test_rejects_bad_names(self) -> None:
        self.assertFalse(self.valid([""]))
        self.assertFalse(self.valid(["a" * 101]))
        self.assertTrue(self.valid(["a" * 100]))
        for name in ("Render", "-render", "render_sample", "render sample"):
            self.assertFalse(self.valid([name]), name)


class OlderVersionsTest(unittest.TestCase):
    def test_030_example_is_valid_under_030(self) -> None:
        validator = jsonschema.Draft202012Validator(_load("task/0.3.0.json"))
        self.assertTrue(validator.is_valid(_load("examples/task-0.3.0.json")))

    def test_030_spec_is_valid_under_040_with_only_version_fields_changed(self) -> None:
        spec = _load("examples/task-0.3.0.json")
        spec["$schema"] = _load("task/0.4.0.json")["$id"]
        spec["schema_version"] = "0.4.0"
        self.assertTrue(jsonschema.Draft202012Validator(_load("task/0.4.0.json")).is_valid(spec))

    def test_030_does_not_know_the_field(self) -> None:
        spec = _load("examples/task-0.3.0.json")
        spec["acceptance_criteria"][0]["check_with_artifacts"] = ["render-sample"]
        self.assertFalse(jsonschema.Draft202012Validator(_load("task/0.3.0.json")).is_valid(spec))


if __name__ == "__main__":
    unittest.main()
