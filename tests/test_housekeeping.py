"""Tests for actions/housekeeping/housekeeping.py. Run with: python -m unittest discover -s tests"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import os
import pathlib
import re
import sys
import tempfile
import unittest
import urllib.parse
from typing import Any
from unittest import mock

_PATH = pathlib.Path(__file__).resolve().parents[1] / "actions" / "housekeeping" / "housekeeping.py"
_spec = importlib.util.spec_from_file_location("housekeeping", _PATH)
assert _spec and _spec.loader
housekeeping = importlib.util.module_from_spec(_spec)
sys.modules["housekeeping"] = housekeeping  # dataclasses look their module up here
_spec.loader.exec_module(housekeeping)

REPO = "example-owner/example-repo"


def approves(number: int, digest: str = "0123456789abcdef") -> str:
    return f"Approves spec {digest} of #{number}"


class FakeApi:
    """The few GitHub endpoints the action uses, in memory. Listings are paged like GitHub's:
    against the current state, so a script that deletes while paging would skip items."""

    def __init__(self) -> None:
        self.labels: dict[str, str] = {"factory": "Processed by the software factory"}
        self.issues: dict[int, dict[str, Any]] = {}
        self.calls: list[tuple[str, str]] = []
        self.reads: dict[int, int] = {}
        self.reopen_on_read: dict[int, int] = {}  # issue -> the read from which it is open
        self.fail: dict[tuple[str, str], int] = {}  # (method, path) -> HTTP status

    def add_issue(self, number: int, state: str, *labels: str, pull: bool = False) -> None:
        self.issues[number] = {"number": number, "state": state, "labels": list(labels),
                               "pull": pull}

    def add_approval(self, number: int, state: str, digest: str = "0123456789abcdef",
                     description: str | None = None) -> str:
        name = f"factory:approve-{number:016x}"
        self.labels[name] = approves(number, digest) if description is None else description
        if number not in self.issues:
            self.add_issue(number, state)
        return name

    def call(self, method: str, path: str) -> Any:
        self.calls.append((method, path))
        if (method, path) in self.fail:
            raise housekeeping.ApiError(self.fail[(method, path)], f"{method} {path} failed")
        url = urllib.parse.urlsplit(path)
        query = urllib.parse.parse_qs(url.query)
        base = f"repos/{REPO}"
        if method == "GET" and url.path == f"{base}/labels":
            listed = [{"name": n, "description": d} for n, d in sorted(self.labels.items())]
            return self.page(listed, query)
        if method == "GET" and url.path == f"{base}/issues":
            wanted = query["labels"][0]
            found = [self.shown(i) for _, i in sorted(self.issues.items())
                     if i["state"] == query["state"][0] and wanted in i["labels"]]
            return self.page(found, query)
        found_issue = re.fullmatch(rf"{base}/issues/(\d+)", url.path)
        if method == "GET" and found_issue:
            number = int(found_issue.group(1))
            if number not in self.issues:
                raise housekeeping.ApiError(404, f"{path} not found")
            self.reads[number] = self.reads.get(number, 0) + 1
            if self.reads[number] >= self.reopen_on_read.get(number, 10**9):
                self.issues[number]["state"] = "open"
            return self.shown(self.issues[number])
        removal = re.fullmatch(rf"{base}/issues/(\d+)/labels/(.+)", url.path)
        if method == "DELETE" and removal:
            issue = self.issues[int(removal.group(1))]
            name = urllib.parse.unquote(removal.group(2))
            if name not in issue["labels"]:
                raise housekeeping.ApiError(404, "label is not on the issue")
            issue["labels"].remove(name)
            return None
        deletion = re.fullmatch(rf"{base}/labels/(.+)", url.path)
        if method == "DELETE" and deletion:
            name = urllib.parse.unquote(deletion.group(1))
            if name not in self.labels:
                raise housekeeping.ApiError(404, "no such label")
            del self.labels[name]
            for issue in self.issues.values():
                if name in issue["labels"]:
                    issue["labels"].remove(name)
            return None
        raise AssertionError(f"unexpected call {method} {path}")

    @staticmethod
    def shown(issue: dict[str, Any]) -> dict[str, Any]:
        out = {"number": issue["number"], "state": issue["state"],
               "labels": [{"name": n} for n in issue["labels"]]}
        if issue["pull"]:
            out["pull_request"] = {}
        return out

    @staticmethod
    def page(items: list[dict[str, Any]], query: dict[str, list[str]]) -> list[dict[str, Any]]:
        size, page = int(query["per_page"][0]), int(query["page"][0])
        assert size == 100
        return items[(page - 1) * size: page * size]

    def writes(self) -> list[tuple[str, str]]:
        return [c for c in self.calls if c[0] != "GET"]


def run(api: FakeApi, dry_run: bool = False) -> Any:
    return housekeeping.run(api, REPO, dry_run)


class ApprovalLabels(unittest.TestCase):
    def setUp(self) -> None:
        self.api = FakeApi()

    def test_label_of_a_closed_issue_is_deleted_and_of_an_open_issue_kept(self) -> None:
        closed = self.api.add_approval(5, "closed")
        opened = self.api.add_approval(6, "open")
        report = run(self.api)
        self.assertNotIn(closed, self.api.labels)
        self.assertIn(opened, self.api.labels)
        self.assertEqual(len(report.done), 1)
        self.assertIn("#5", report.done[0])

    def test_hand_written_description_survives(self) -> None:
        near_misses = [
            "made by hand",
            "",
            "Approves spec 0123456789abcdef of #5 and more",
            "Approves spec 0123456789ABCDEF of #5",
            "Approves spec 0123456789abcde of #5",
            "see Approves spec 0123456789abcdef of #5",
            "Approves spec 0123456789abcdef of #5\n",
            "Approves spec 0123456789abcdef of #five",
        ]
        names = []
        for i, description in enumerate(near_misses, start=1):
            name = f"factory:approve-{'f' * 15}{i:x}"
            self.api.labels[name] = description
            names.append(name)
        self.api.add_issue(5, "closed")
        report = run(self.api)
        self.assertEqual(sorted(self.api.labels), sorted(["factory", *names]))
        self.assertEqual(report.done, [])
        self.assertEqual(len(report.kept), len(near_misses))
        self.assertEqual(self.api.writes(), [])

    def test_labels_that_are_not_approval_labels_survive(self) -> None:
        for name in ("bug", "track:search", "factory:spec-ready", "factory:approve",
                     "approve-0123456789abcdef", "factory", "factory:in-review"):
            self.api.labels[name] = approves(5)
        self.api.add_issue(5, "closed")
        before = dict(self.api.labels)
        run(self.api)
        self.assertEqual(self.api.labels, before)

    def test_closed_issue_keeps_its_other_labels(self) -> None:
        name = self.api.add_approval(5, "closed")
        self.api.issues[5]["labels"] = ["factory", "bug", name]
        run(self.api)
        self.assertEqual(self.api.issues[5]["labels"], ["factory", "bug"])

    def test_reads_every_page_of_labels(self) -> None:
        for number in range(1, 251):
            self.api.add_approval(number, "closed")
        for i in range(120):
            self.api.labels[f"track:t{i}"] = "other"
        report = run(self.api)
        self.assertEqual(len(report.done), 250)
        self.assertEqual(sorted(self.api.labels),
                         sorted(["factory", *[f"track:t{i}" for i in range(120)]]))
        gets = [c for c in self.api.calls if c[1].startswith(f"repos/{REPO}/labels?")]
        self.assertEqual(len(gets), 4)  # 371 labels: three full pages and a short one

    def test_issue_reopened_before_the_read_keeps_its_label(self) -> None:
        name = self.api.add_approval(5, "closed")
        self.api.reopen_on_read[5] = 1
        report = run(self.api)
        self.assertIn(name, self.api.labels)
        self.assertEqual(report.done, [])
        self.assertEqual(self.api.writes(), [])

    def test_unreadable_issue_is_reported_and_the_rest_goes_on(self) -> None:
        first = self.api.add_approval(5, "closed")
        second = self.api.add_approval(6, "closed")
        self.api.fail[("GET", f"repos/{REPO}/issues/5")] = 500
        report = run(self.api)
        self.assertIn(first, self.api.labels)
        self.assertNotIn(second, self.api.labels)
        self.assertEqual(len(report.failed), 1)

    def test_missing_issue_is_left_alone(self) -> None:
        name = f"factory:approve-{9:016x}"
        self.api.labels[name] = approves(9)
        report = run(self.api)
        self.assertIn(name, self.api.labels)
        self.assertEqual(report.failed, [])


class StatusLabels(unittest.TestCase):
    def setUp(self) -> None:
        self.api = FakeApi()

    def test_closed_issue_loses_its_status_labels_and_keeps_the_rest(self) -> None:
        self.api.add_issue(5, "closed", "factory", "factory:spec-ready", "factory:in-review", "bug")
        report = run(self.api)
        self.assertEqual(self.api.issues[5]["labels"], ["factory", "bug"])
        self.assertEqual(len(report.done), 2)

    def test_every_status_label_is_removed_from_closed_issues(self) -> None:
        for number, name in enumerate(housekeeping.STATUS_LABELS, start=1):
            self.api.add_issue(number, "closed", "factory", name)
        run(self.api)
        for number in range(1, len(housekeeping.STATUS_LABELS) + 1):
            self.assertEqual(self.api.issues[number]["labels"], ["factory"])

    def test_open_issues_pull_requests_and_the_repository_labels_are_untouched(self) -> None:
        for name in housekeeping.STATUS_LABELS:
            self.api.labels[name] = "status"
        self.api.add_issue(5, "open", "factory", "factory:needs-input")
        self.api.add_issue(6, "closed", "factory:in-review", pull=True)
        before = dict(self.api.labels)
        run(self.api)
        self.assertEqual(self.api.issues[5]["labels"], ["factory", "factory:needs-input"])
        self.assertEqual(self.api.issues[6]["labels"], ["factory:in-review"])
        self.assertEqual(self.api.labels, before)
        self.assertEqual(self.api.writes(), [])

    def test_reads_every_page_of_closed_issues(self) -> None:
        for number in range(1, 251):
            self.api.add_issue(number, "closed", "factory", "factory:spec-ready")
        for number in range(251, 351):
            self.api.add_issue(number, "open", "factory", "factory:spec-ready")
        report = run(self.api)
        self.assertEqual(len(report.done), 250)
        self.assertTrue(all(i["labels"] == ["factory"] for n, i in self.api.issues.items()
                            if n <= 250))
        self.assertTrue(all(i["labels"] == ["factory", "factory:spec-ready"]
                            for n, i in self.api.issues.items() if n > 250))

    def test_issue_reopened_between_listing_and_write_keeps_its_label(self) -> None:
        self.api.add_issue(5, "closed", "factory", "factory:in-review")
        self.api.add_issue(6, "closed", "factory", "factory:in-review")
        self.api.reopen_on_read[5] = 1  # the list showed it closed; the re-read shows it open
        report = run(self.api)
        self.assertEqual(self.api.issues[5]["labels"], ["factory", "factory:in-review"])
        self.assertEqual(self.api.issues[6]["labels"], ["factory"])
        self.assertTrue(any("#5" in k and "reopened" in k for k in report.kept))

    def test_a_label_gone_meanwhile_is_not_a_failure(self) -> None:
        self.api.add_issue(5, "closed", "factory", "factory:in-review")
        name = urllib.parse.quote("factory:in-review", safe="")
        self.api.fail[("DELETE", f"repos/{REPO}/issues/5/labels/{name}")] = 404
        self.assertEqual(run(self.api).failed, [])

    def test_a_failed_write_is_reported_and_the_rest_goes_on(self) -> None:
        self.api.add_issue(5, "closed", "factory", "factory:in-review")
        self.api.add_issue(6, "closed", "factory", "factory:in-review")
        name = urllib.parse.quote("factory:in-review", safe="")
        self.api.fail[("DELETE", f"repos/{REPO}/issues/5/labels/{name}")] = 403
        report = run(self.api)
        self.assertEqual(len(report.failed), 1)
        self.assertEqual(self.api.issues[6]["labels"], ["factory"])


class Runs(unittest.TestCase):
    def test_dry_run_changes_nothing(self) -> None:
        api = FakeApi()
        api.add_approval(5, "closed")
        api.add_issue(6, "closed", "factory", "factory:spec-ready")
        report = run(api, dry_run=True)
        self.assertEqual(len(report.done), 2)
        self.assertEqual(api.writes(), [])

    def test_a_second_run_finds_nothing_to_do(self) -> None:
        api = FakeApi()
        api.add_approval(5, "closed")
        api.add_issue(6, "closed", "factory", "factory:spec-ready")
        run(api)
        self.assertEqual(run(api).done, [])

    def test_main_writes_the_summary_and_exits_nonzero_on_a_failed_write(self) -> None:
        api = FakeApi()
        api.add_issue(5, "closed", "factory", "factory:in-review")
        name = urllib.parse.quote("factory:in-review", safe="")
        api.fail[("DELETE", f"repos/{REPO}/issues/5/labels/{name}")] = 403
        with tempfile.TemporaryDirectory() as tmp:
            summary = pathlib.Path(tmp) / "summary.md"
            env = {"GITHUB_TOKEN": "t", "GITHUB_REPOSITORY": REPO,
                   "GITHUB_STEP_SUMMARY": str(summary)}
            out = io.StringIO()
            with (mock.patch.dict(os.environ, env), mock.patch.object(
                    housekeeping, "GitHub", return_value=api), contextlib.redirect_stdout(out)):
                code = housekeeping.main([])
            text = summary.read_text(encoding="utf-8")
        self.assertEqual(code, 1)
        self.assertIn("Failed:", text)
        self.assertEqual(text, out.getvalue())

    def test_main_needs_a_token_and_a_repository(self) -> None:
        with mock.patch.dict(os.environ, {}, clear=True), contextlib.redirect_stderr(
                io.StringIO()):
            self.assertEqual(housekeeping.main([]), 1)


class PinnedToTheFactory(unittest.TestCase):
    """The label rules live in the software factory too (tools/factory_spec.py APPROVE_PREFIX,
    tools/factory_run.py LABELS and approve_label_issue); change both together."""

    def test_status_labels(self) -> None:
        self.assertEqual(housekeeping.STATUS_LABELS, (
            "factory:spec-ready", "factory:needs-input", "factory:in-review",
            "factory:needs-human", "factory:blocked-limits"))

    def test_approval_label_rule(self) -> None:
        self.assertEqual(housekeeping.APPROVE_PREFIX, "factory:approve-")
        self.assertEqual(housekeeping.APPROVE_DESCRIPTION.pattern,
                         r"Approves spec [0-9a-f]{16} of #(\d+)")
        match = housekeeping.APPROVE_DESCRIPTION.fullmatch("Approves spec 0123456789abcdef of #42")
        self.assertTrue(match and match.group(1) == "42")


if __name__ == "__main__":
    unittest.main()
