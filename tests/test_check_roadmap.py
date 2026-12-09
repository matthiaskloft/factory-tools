"""Tests for actions/roadmap/check_roadmap.py. Run with: python -m unittest discover -s tests"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import pathlib
import sys
import tempfile
import unittest
import urllib.error
from unittest import mock

_PATH = pathlib.Path(__file__).resolve().parents[1] / "actions" / "roadmap" / "check_roadmap.py"
_spec = importlib.util.spec_from_file_location("check_roadmap", _PATH)
assert _spec and _spec.loader
check_roadmap = importlib.util.module_from_spec(_spec)
sys.modules["check_roadmap"] = check_roadmap  # dataclasses look their module up here
_spec.loader.exec_module(check_roadmap)
Issue = check_roadmap.Issue

ROADMAP = """# Roadmap

Intro text.

## Search `track:search`

- #1 first
- #2 second

## Docs `track:docs`

- #3 docs
"""


def open_issue(number: int, *tracks: str) -> Issue:
    return Issue(number, True, "", tuple(tracks))


def closed_issue(number: int, *tracks: str, reason: str = "") -> Issue:
    return Issue(number, False, "2026-11", tuple(tracks), reason)


BASE = {1: open_issue(1, "track:search"), 2: open_issue(2, "track:search"),
        3: open_issue(3, "track:docs")}


class Check(unittest.TestCase):
    def test_consistent_roadmap_passes(self) -> None:
        result = check_roadmap.check(ROADMAP, {**BASE, 4: open_issue(4)})
        self.assertEqual(result.problems, [])
        self.assertEqual(result.roadmap, ROADMAP)

    def test_closed_issue_moves_to_archive(self) -> None:
        issues = {**BASE, 1: closed_issue(1, "track:search")}
        result = check_roadmap.check(ROADMAP, issues)
        self.assertNotIn("- #1 first", result.roadmap)
        self.assertEqual(result.archived, {"2026-11": ["- #1 first (track:search)\n"]})
        self.assertEqual(result.problems, ["#1 is closed and belongs in the archive"])

    def test_close_reason_is_kept(self) -> None:
        issues = {**BASE, 3: closed_issue(3, "track:docs", reason="not planned")}
        result = check_roadmap.check(ROADMAP, issues)
        self.assertEqual(result.archived["2026-11"], ["- #3 docs (track:docs, not planned)\n"])

    def test_archiving_a_whole_track_leaves_one_blank_line(self) -> None:
        issues = {**BASE, 3: closed_issue(3, "track:docs")}
        text = ROADMAP.replace("- #3 docs\n", "- #3 docs\n\n## Later\n")
        self.assertIn("`track:docs`\n\n## Later", check_roadmap.check(text, issues).roadmap)

    def test_missing_issue_is_added_at_end_of_its_track(self) -> None:
        issues = {**BASE, 9: open_issue(9, "track:search")}
        result = check_roadmap.check(ROADMAP, issues)
        self.assertIn("- #2 second\n- #9 (unsorted)\n", result.roadmap)
        self.assertEqual(check_roadmap.check(result.roadmap, issues).problems, [])

    def test_issue_added_to_empty_track_goes_after_its_text(self) -> None:
        text = ROADMAP + "\n## New `track:new`\n\nIntro.\n\n## End\n"
        issues = {**BASE, 9: open_issue(9, "track:new")}
        result = check_roadmap.check(text, issues)
        self.assertIn("`track:new`\n\nIntro.\n\n- #9 (unsorted)\n\n## End\n", result.roadmap)

    def test_wrapped_reason_moves_as_one_item(self) -> None:
        text = ROADMAP.replace("- #1 first\n", "- #1 first that\n  wraps here\n")
        archived = check_roadmap.check(text, {**BASE, 1: closed_issue(1, "track:search")})
        self.assertNotIn("wraps", archived.roadmap)
        self.assertEqual(archived.archived["2026-11"],
                         ["- #1 first that (track:search)\n  wraps here\n"])
        text = ROADMAP.replace("- #2 second\n", "- #2 second that\n  wraps here\n")
        added = check_roadmap.check(text, {**BASE, 9: open_issue(9, "track:search")})
        self.assertIn("  wraps here\n- #9 (unsorted)\n", added.roadmap)

    def test_item_with_paragraphs_and_sublist_moves_whole(self) -> None:
        item = "- #1 first\n\n  More rationale.\n\n  - a sub-point\n"
        text = ROADMAP.replace("- #1 first\n", item)
        archived = check_roadmap.check(text, {**BASE, 1: closed_issue(1, "track:search")})
        self.assertNotIn("rationale", archived.roadmap)
        self.assertNotIn("sub-point", archived.roadmap)
        self.assertEqual(archived.problems, ["#1 is closed and belongs in the archive"])
        text = ROADMAP.replace("- #2 second\n", "- #2 second\n\n  More rationale.\n")
        added = check_roadmap.check(text, {**BASE, 9: open_issue(9, "track:search")})
        self.assertIn("  More rationale.\n- #9 (unsorted)\n", added.roadmap)

    def test_fence_closes_only_on_its_own_delimiter(self) -> None:
        tildes = "~" * 4  # built so the public check does not read it as a home path
        example = f"{tildes}markdown\n```\n- #1 example only\n```\n{tildes}\n"
        text = ROADMAP.replace("- #3 docs\n", "- #3 docs\n\n" + example)
        result = check_roadmap.check(text, {**BASE, 1: closed_issue(1, "track:search")})
        self.assertIn("- #1 example only", result.roadmap)
        self.assertEqual(result.archived["2026-11"], ["- #1 first (track:search)\n"])

    def test_last_line_without_newline(self) -> None:
        issues = {**BASE, 9: open_issue(9, "track:docs")}
        result = check_roadmap.check(ROADMAP.rstrip("\n"), issues)
        self.assertTrue(result.roadmap.endswith("- #3 docs\n- #9 (unsorted)\n"))

    def test_other_list_forms_are_reported_not_duplicated(self) -> None:
        for form in ("* #1 a", "- [#1](https://example.org) a", "- [ ] #1 a", "1. #1 a",
                     "  - #1 a"):
            with self.subTest(form=form):
                text = ROADMAP.replace("- #1 first", form)
                result = check_roadmap.check(text, BASE)
                self.assertEqual(result.problems,
                                 ["#1 in track:search: write it as `- #1 <reason>`"])
                self.assertEqual(result.roadmap.count("#1"), 1)

    def test_free_text_outside_tracks_and_fences(self) -> None:
        text = "- #7 in the intro\n" + ROADMAP + "\n```text\n- #8 example\n```\n"
        self.assertEqual(check_roadmap.check(text, BASE).problems, [])

    def test_label_mismatches_are_reported_not_fixed(self) -> None:
        issues = {1: open_issue(1, "track:docs"), 2: open_issue(2),
                  3: open_issue(3, "track:docs"), 5: open_issue(5, "track:a", "track:b"),
                  6: open_issue(6, "track:gone")}
        result = check_roadmap.check(ROADMAP, issues)
        self.assertEqual(result.roadmap, ROADMAP)
        self.assertEqual(result.problems, [
            "#1 is under track:search but has track:docs",
            "#2 is under track:search but has no track label",
            "#5 has more than one track label",
            "#6 has track:gone, which has no section"])

    def test_unknown_and_duplicate_lines(self) -> None:
        text = ROADMAP.replace("#2 second", "#8 gone") + "- #1 again\n"
        joined = "\n".join(check_roadmap.check(text, BASE).problems)
        for expected in ("#8 is not an open or closed issue", "#1 is listed more than once",
                         "#1 is under track:docs", "#2 has track:search but is not"):
            self.assertIn(expected, joined)

    def test_closed_before_listed_is_archived_once(self) -> None:
        issues = {**BASE, 9: closed_issue(9, "track:docs")}
        result = check_roadmap.check(ROADMAP, issues)
        self.assertEqual(result.archived, {"2026-11": ["- #9 (track:docs)\n"]})
        self.assertEqual(check_roadmap.check(ROADMAP, issues, {9}).problems, [])


    def test_closed_item_is_archived_once(self) -> None:
        issues = {**BASE, 1: closed_issue(1, "track:search")}
        twice = ROADMAP.replace("- #2 second", "- #1 again\n- #2 second")
        result = check_roadmap.check(twice, issues)
        self.assertEqual(result.archived, {"2026-11": ["- #1 first (track:search)\n"]})
        self.assertNotIn("#1", result.roadmap)
        # already in the archive, e.g. after a run that failed before writing the roadmap
        again = check_roadmap.check(ROADMAP, issues, {1})
        self.assertEqual(again.archived, {})
        self.assertNotIn("#1", again.roadmap)

    def test_unindented_line_after_an_item_is_reported(self) -> None:
        text = ROADMAP.replace("- #1 first\n", "- #1 first that wraps\nonto a line\n")
        joined = "\n".join(check_roadmap.check(text, BASE).problems)
        self.assertIn("#1: the line after it is not indented", joined)
        self.assertEqual(check_roadmap.check(ROADMAP, BASE).problems, [])

class Archive(unittest.TestCase):
    def test_new_archive_and_existing_month(self) -> None:
        first = check_roadmap.add_to_archive("", {"2026-11": ["- #1 a (track:x)\n"]})
        self.assertTrue(first.startswith("# Roadmap archive"))
        second = check_roadmap.add_to_archive(first, {"2026-11": ["- #2 b (track:x)\n"],
                                                     "2026-12": ["- #3 c (track:x)\n"]})
        self.assertIn("## 2026-11\n\n- #1 a (track:x)\n- #2 b (track:x)\n\n## 2026-12\n\n- #3 c",
                      second)
        self.assertEqual(second.count("## 2026-11"), 1)

    def test_month_in_the_middle_and_earlier_month(self) -> None:
        text = "# A\n\n## 2026-10\n\n- #1 a\n\n## 2026-12\n\n- #3 c\n"
        out = check_roadmap.add_to_archive(text, {"2026-10": ["- #2 b\n"],
                                                  "2026-11": ["- #4 d\n"],
                                                  "2026-09": ["- #5 e\n"]})
        self.assertEqual(out, "# A\n\n## 2026-09\n\n- #5 e\n\n## 2026-10\n\n- #1 a\n- #2 b\n\n"
                              "## 2026-11\n\n- #4 d\n\n## 2026-12\n\n- #3 c\n")

    def test_empty_month_and_trailing_space(self) -> None:
        text = "# A\n\n## 2026-11 \n## 2026-12\n\n- #3 c\n"
        out = check_roadmap.add_to_archive(text, {"2026-11": ["- #1 a\n"]})
        self.assertEqual(out, "# A\n\n## 2026-11 \n\n- #1 a\n## 2026-12\n\n- #3 c\n")


def api_page(items: list[dict]) -> mock.MagicMock:
    response = mock.MagicMock()
    response.__enter__.return_value = io.BytesIO(json.dumps(items).encode())
    return response


def api_issue(number: int, state: str = "open", labels: tuple[str, ...] = (),
              **extra: object) -> dict:
    return {"number": number, "state": state, "closed_at": None if state == "open"
            else "2026-11-30T23:30:00Z", "labels": [{"name": n} for n in labels], **extra}


class Fetch(unittest.TestCase):
    def test_pages_pull_requests_and_labels(self) -> None:
        page1 = [api_issue(n) for n in range(1, 100)] + [api_issue(100, pull_request={})]
        page2 = [api_issue(101, "closed", ("bug", "track:x"), state_reason="not_planned")]
        with mock.patch.dict(os.environ, {"GITHUB_TOKEN": "t"}), \
                mock.patch.object(check_roadmap.urllib.request, "urlopen",
                                  side_effect=[api_page(page1), api_page(page2)]):
            issues = check_roadmap.fetch_issues("o/r")
        self.assertNotIn(100, issues)
        self.assertEqual(len(issues), 100)
        self.assertEqual(issues[101], Issue(101, False, "2026-11", ("track:x",), "not planned"))


class Main(unittest.TestCase):
    def run_main(self, *args: str, env: dict[str, str], fetch: object
                 ) -> tuple[int, str, pathlib.Path]:
        root = pathlib.Path(self.enterContext(tempfile.TemporaryDirectory()))
        (root / "ROADMAP.md").write_text(ROADMAP, encoding="utf-8")
        out = io.StringIO()
        with mock.patch.dict(os.environ, env), \
                mock.patch.object(check_roadmap, "fetch_issues", side_effect=fetch), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = check_roadmap.main(["--root", str(root), "--repo", "o/r", *args])
        return code, out.getvalue(), root

    def test_offline_skips_locally_and_fails_in_ci(self) -> None:
        offline = check_roadmap.OfflineError("GitHub unreachable")
        code, out, _ = self.run_main(env={"CI": ""}, fetch=offline)
        self.assertEqual((code, "skipped" in out), (0, True))
        code, out, _ = self.run_main(env={"CI": "true"}, fetch=offline)
        self.assertEqual((code, "failed in CI" in out), (1, True))

    def test_http_error_is_not_offline(self) -> None:
        real_fetch = check_roadmap.fetch_issues

        def fail(_repo: str) -> None:
            error = urllib.error.HTTPError("u", 401, "no", None, None)  # type: ignore[arg-type]
            with mock.patch.object(check_roadmap.urllib.request, "urlopen", side_effect=error), \
                    mock.patch.dict(os.environ, {"GITHUB_TOKEN": "t"}):
                return real_fetch("o/r")
        code, out, _ = self.run_main(env={"CI": ""}, fetch=fail)
        self.assertEqual((code, "answered 401" in out), (1, True))

    def test_fix_writes_archive_and_roadmap_and_is_idempotent(self) -> None:
        issues = {**BASE, 1: closed_issue(1, "track:search"), 9: open_issue(9, "track:docs")}
        code, out, root = self.run_main(env={"CI": ""}, fetch=lambda _r: issues)
        self.assertEqual(code, 1)
        self.assertEqual((root / "ROADMAP.md").read_text(encoding="utf-8"), ROADMAP)
        code, out, root = self.run_main("--fix", env={"CI": ""}, fetch=lambda _r: issues)
        self.assertEqual(code, 0)
        self.assertIn("archived #1 under 2026-11", out)
        self.assertIn("added #9 to the end of track:docs", out)
        roadmap = (root / "ROADMAP.md").read_text(encoding="utf-8")
        archive = (root / "docs" / "roadmap-archive.md").read_text(encoding="utf-8")
        self.assertNotIn("#1", roadmap)
        self.assertIn("- #1 first (track:search)", archive)
        self.assertEqual(check_roadmap.check(roadmap, issues,
                                             check_roadmap.archive_numbers(archive)).problems, [])


if __name__ == "__main__":
    unittest.main()
