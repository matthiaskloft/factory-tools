"""Remove the labels a closed factory issue no longer needs.

Usage: python actions/housekeeping/housekeeping.py [--dry-run] [--repo OWNER/NAME]

Works from GitHub's state alone, so it does the same whatever started it (an issue closing, the
daily schedule, a manual run) and picks up what an earlier failed run left. Two things:

- Approval labels: each `factory:approve-*` label whose description is exactly the factory's
  `Approves spec <16 hex digits> of #<N>` and whose issue N is closed is deleted from the
  repository. A label with any other description is never touched, nor is the approval label of an
  open issue (the factory's `tidy` command decides those; it knows the maintainer and the spec).
- Status labels: `factory:spec-ready`, `factory:needs-input`, `factory:in-review`,
  `factory:needs-human` and `factory:blocked-limits` are removed from closed issues. The labels stay
  in the repository, and so does `factory`, the record that the factory handled the issue.

An issue is read again just before each write; one that was reopened is skipped. A reopen between
that read and the write still loses its label; the next spec stage sets its status label again.

Reads GITHUB_TOKEN (needs `issues: write`) and GITHUB_REPOSITORY. Writes what it did to the job
summary ($GITHUB_STEP_SUMMARY) and to stdout; posts nothing. Standard library only. Repositories
call it as the action in this folder.
"""

from __future__ import annotations

import argparse
import http.client
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Protocol

# These two mirror the software factory (tools/factory_spec.py APPROVE_PREFIX and
# tools/factory_run.py approve_label_issue, LABELS); they live in two repositories, and
# tests/test_housekeeping.py pins them to the factory's values.
APPROVE_PREFIX = "factory:approve-"
APPROVE_DESCRIPTION = re.compile(r"Approves spec [0-9a-f]{16} of #(\d+)")
STATUS_LABELS = (
    "factory:spec-ready",
    "factory:needs-input",
    "factory:in-review",
    "factory:needs-human",
    "factory:blocked-limits",
)
PAGE = 100


class ApiError(Exception):
    """A GitHub request failed; `status` is the HTTP status, 0 when GitHub was unreachable."""

    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status


class Api(Protocol):
    def call(self, method: str, path: str) -> Any: ...


class GitHub:
    def __init__(self, token: str) -> None:
        self.token = token

    def call(self, method: str, path: str) -> Any:
        request = urllib.request.Request(
            f"https://api.github.com/{path}",
            method=method,
            headers={
                "Authorization": f"Bearer {self.token}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                body = response.read()
        except urllib.error.HTTPError as exc:
            raise ApiError(exc.code, f"{method} {path}: GitHub answered {exc.code}") from exc
        except (OSError, http.client.HTTPException) as exc:  # URLError is an OSError
            raise ApiError(0, f"{method} {path}: GitHub unreachable ({exc})") from exc
        return json.loads(body) if body else None


@dataclass
class Report:
    done: list[str] = field(default_factory=list)
    kept: list[str] = field(default_factory=list)
    failed: list[str] = field(default_factory=list)


def quote(name: str) -> str:
    return urllib.parse.quote(name, safe="")


def pages(api: Api, path: str) -> list[dict[str, Any]]:
    """Every item of a list endpoint. All pages are read before anything is changed: deleting
    while paging would shift the pages and skip items."""
    sep = "&" if "?" in path else "?"
    items: list[dict[str, Any]] = []
    page = 1
    while True:
        batch = api.call("GET", f"{path}{sep}per_page={PAGE}&page={page}")
        items += batch
        if len(batch) < PAGE:
            return items
        page += 1


def approval_labels(api: Api, repo: str, report: Report, dry_run: bool) -> None:
    for label in pages(api, f"repos/{repo}/labels"):
        name = label["name"]
        if not name.startswith(APPROVE_PREFIX):
            continue
        found = APPROVE_DESCRIPTION.fullmatch(label.get("description") or "")
        if not found:
            report.kept.append(f"{name}: its description is not the factory's")
            continue
        number = int(found.group(1))
        try:
            state = api.call("GET", f"repos/{repo}/issues/{number}")["state"]
            if state != "closed":
                continue  # an open issue's label is for `tidy` to judge
            if not dry_run:
                api.call("DELETE", f"repos/{repo}/labels/{quote(name)}")
            report.done.append(f"deleted label {name} (issue #{number} is closed)")
        except ApiError as exc:
            if exc.status == 404:  # the issue or the label is gone already
                report.kept.append(f"{name}: issue #{number} or the label no longer exists")
            else:
                report.failed.append(f"{name}: {exc}")


def status_labels(api: Api, repo: str, report: Report, dry_run: bool) -> None:
    for name in STATUS_LABELS:
        closed = pages(api, f"repos/{repo}/issues?state=closed&labels={quote(name)}")
        for item in closed:
            if "pull_request" in item:
                continue
            number = item["number"]
            try:
                if api.call("GET", f"repos/{repo}/issues/{number}")["state"] != "closed":
                    report.kept.append(f"{name} on #{number}: the issue was reopened")
                    continue
                if not dry_run:
                    api.call("DELETE", f"repos/{repo}/issues/{number}/labels/{quote(name)}")
                report.done.append(f"removed {name} from #{number}")
            except ApiError as exc:
                if exc.status == 404:  # the label is not on the issue any more
                    continue
                report.failed.append(f"{name} on #{number}: {exc}")


def summary(report: Report, dry_run: bool) -> str:
    lines = ["## Factory housekeeping" + (" (dry run, nothing changed)" if dry_run else ""), ""]
    for title, items in (
        ("Done", report.done),
        ("Left alone", report.kept),
        ("Failed", report.failed),
    ):
        if items:
            lines += [f"{title}:", "", *(f"- {item}" for item in items), ""]
    if not (report.done or report.kept or report.failed):
        lines.append("Nothing to do.")
    return "\n".join(lines).rstrip() + "\n"


def run(api: Api, repo: str, dry_run: bool = False) -> Report:
    report = Report()
    approval_labels(api, repo, report, dry_run)
    status_labels(api, repo, report, dry_run)
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--dry-run", action="store_true", help="only report what it would do")
    parser.add_argument("--repo", help="OWNER/NAME; default GITHUB_REPOSITORY")
    args = parser.parse_args(argv)
    repo = args.repo or os.environ.get("GITHUB_REPOSITORY", "")
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN", "")
    if not repo or not token:
        print(
            "housekeeping failed: needs GITHUB_REPOSITORY (or --repo) and GITHUB_TOKEN",
            file=sys.stderr,
        )
        return 1
    try:
        report = run(GitHub(token), repo, args.dry_run)
    except ApiError as exc:
        print(f"housekeeping failed: {exc}", file=sys.stderr)
        return 1
    text = summary(report, args.dry_run)
    print(text, end="")
    target = os.environ.get("GITHUB_STEP_SUMMARY")
    if target:
        with open(target, "a", encoding="utf-8") as handle:
            handle.write(text)
    return 1 if report.failed else 0


if __name__ == "__main__":
    sys.exit(main())
