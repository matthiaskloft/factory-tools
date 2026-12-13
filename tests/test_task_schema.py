"""Tests for schemas/task/0.5.0.json. Run with: python -m unittest discover -s tests"""

from __future__ import annotations

import copy
import json
import pathlib
import unittest

import jsonschema

SCHEMAS = pathlib.Path(__file__).resolve().parents[1] / "schemas"


def _load(path: str) -> dict:
    return json.loads((SCHEMAS / path).read_text(encoding="utf-8"))


class CheckWithStdRefTest(unittest.TestCase):
    def setUp(self) -> None:
        self.validator = jsonschema.Draft202012Validator(_load("task/0.5.0.json"))
        self.spec = _load("examples/task-0.5.0.json")
        self.criterion = next(
            c for c in self.spec["acceptance_criteria"] if "check_with_std_ref" in c
        )

    def valid(self, value: object) -> bool:
        spec = copy.deepcopy(self.spec)
        for c in spec["acceptance_criteria"]:
            if c["id"] == self.criterion["id"]:
                c["check_with_std_ref"] = value
        return self.validator.is_valid(spec)

    def test_example_is_valid(self) -> None:
        self.assertTrue(self.validator.is_valid(self.spec))

    def test_accepts_reference_names(self) -> None:
        self.assertTrue(self.valid(["render-sample"]))
        self.assertTrue(self.valid(["render-sample", "render-sample-html", "a1"]))

    def test_field_is_optional(self) -> None:
        spec = copy.deepcopy(self.spec)
        for c in spec["acceptance_criteria"]:
            c.pop("check_with_std_ref", None)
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

    def test_old_name_is_not_known_in_050(self) -> None:
        spec = copy.deepcopy(self.spec)
        for c in spec["acceptance_criteria"]:
            if "check_with_std_ref" in c:
                c["check_with_artifacts"] = c.pop("check_with_std_ref")
        self.assertFalse(self.validator.is_valid(spec))


class CheckWithExampleTest(unittest.TestCase):
    def setUp(self) -> None:
        self.validator = jsonschema.Draft202012Validator(_load("task/0.5.0.json"))
        self.spec = _load("examples/task-0.5.0.json")
        self.criterion = next(
            c for c in self.spec["acceptance_criteria"] if "check_with_example" in c
        )

    def valid(self, value: object) -> bool:
        spec = copy.deepcopy(self.spec)
        for c in spec["acceptance_criteria"]:
            if c["id"] == self.criterion["id"]:
                c["check_with_example"] = value
        return self.validator.is_valid(spec)

    def test_example_is_valid(self) -> None:
        self.assertTrue(self.validator.is_valid(self.spec))

    def test_accepts_a_line_of_text(self) -> None:
        self.assertTrue(self.valid("An empty analysis dict, rendered."))
        self.assertTrue(self.valid("x"))
        self.assertTrue(self.valid("Umlauts \u00e4\u00f6\u00fc in one line"))

    def test_length_limits(self) -> None:
        self.assertTrue(self.valid("a" * 300))
        self.assertFalse(self.valid("a" * 301))
        self.assertFalse(self.valid(""))

    def test_rejects_line_breaks_and_control_characters(self) -> None:
        for bad in ("a\nb", "a\rb", "a\r\nb", "a\tb", "a\x00b", "a\x1bb", "a\x7fb",
                    "a\x85b", "a\u2028b", "a\u2029b", "Example text\n", "a\n\n"):
            self.assertFalse(self.valid(bad), repr(bad))

    def test_rejects_blank_text(self) -> None:
        self.assertFalse(self.valid(" "))
        self.assertFalse(self.valid("   "))

    def test_rejects_non_strings(self) -> None:
        for bad in (1, None, ["text"], {"a": "b"}, True):
            self.assertFalse(self.valid(bad), repr(bad))

    def test_field_is_optional_and_may_sit_with_a_reference(self) -> None:
        spec = copy.deepcopy(self.spec)
        for c in spec["acceptance_criteria"]:
            c.pop("check_with_example", None)
        self.assertTrue(self.validator.is_valid(spec))
        self.assertIn("check_with_std_ref", self.criterion)
        self.assertTrue(self.valid("A case the reference does not hold."))

    def test_does_not_replace_the_verified_by_field(self) -> None:
        spec = copy.deepcopy(self.spec)
        for c in spec["acceptance_criteria"]:
            if c["id"] == self.criterion["id"]:
                del c["verified_by"]
        self.assertFalse(self.validator.is_valid(spec))


class OlderVersionsTest(unittest.TestCase):
    def test_030_example_is_valid_under_030(self) -> None:
        validator = jsonschema.Draft202012Validator(_load("task/0.3.0.json"))
        self.assertTrue(validator.is_valid(_load("examples/task-0.3.0.json")))

    def test_040_example_is_valid_under_040(self) -> None:
        validator = jsonschema.Draft202012Validator(_load("task/0.4.0.json"))
        self.assertTrue(validator.is_valid(_load("examples/task-0.4.0.json")))

    def test_030_spec_is_valid_under_050_with_only_version_fields_changed(self) -> None:
        spec = _load("examples/task-0.3.0.json")
        spec["$schema"] = _load("task/0.5.0.json")["$id"]
        spec["schema_version"] = "0.5.0"
        self.assertTrue(jsonschema.Draft202012Validator(_load("task/0.5.0.json")).is_valid(spec))

    def test_040_spec_is_valid_under_050_once_the_field_is_renamed(self) -> None:
        spec = _load("examples/task-0.4.0.json")
        spec["$schema"] = _load("task/0.5.0.json")["$id"]
        spec["schema_version"] = "0.5.0"
        validator = jsonschema.Draft202012Validator(_load("task/0.5.0.json"))
        self.assertFalse(validator.is_valid(spec))
        for c in spec["acceptance_criteria"]:
            if "check_with_artifacts" in c:
                c["check_with_std_ref"] = c.pop("check_with_artifacts")
        self.assertTrue(validator.is_valid(spec))

    def test_030_does_not_know_the_field(self) -> None:
        spec = _load("examples/task-0.3.0.json")
        spec["acceptance_criteria"][0]["check_with_artifacts"] = ["render-sample"]
        self.assertFalse(jsonschema.Draft202012Validator(_load("task/0.3.0.json")).is_valid(spec))

    def test_040_does_not_know_the_new_fields(self) -> None:
        validator = jsonschema.Draft202012Validator(_load("task/0.4.0.json"))
        new_fields = {"check_with_std_ref": ["render-sample"], "check_with_example": "x"}
        for field, value in new_fields.items():
            spec = _load("examples/task-0.4.0.json")
            spec["acceptance_criteria"][0][field] = value
            self.assertFalse(validator.is_valid(spec), field)


if __name__ == "__main__":
    unittest.main()
