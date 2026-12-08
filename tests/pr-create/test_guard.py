#!/usr/bin/env python3
"""Behavioral gate test for the pr-create guard.

Each fixture in this folder is a JSON snapshot of branch/PR state plus the
request variables. The guard's `decide()` must return the exact decision a
guarded PR creation would make: create / stop, the normalized title and body,
the follow-ups checklist, and the precise `gh` command. These are real,
deterministic assertions over the guard's decision logic (no network, no
`gh`); they are what the CI `pr-create` job runs.

Run:
    python3 tests/pr-create/test_guard.py
Exit 0 when every assertion holds, 1 otherwise.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
GUARD = Path(__file__).resolve().parents[2] / "skills" / "pr-create" / "scripts" / "pr_create_guard.py"

spec = importlib.util.spec_from_file_location("pr_create_guard", GUARD)
guard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(guard)


def decide(fixture: str) -> dict:
    state = json.loads((HERE / fixture).read_text(encoding="utf-8"))
    return guard.decide(state)


def assert_eq(actual, expected, label: str, failures: list) -> None:
    if actual != expected:
        failures.append(f"{label}: expected {expected!r}, got {actual!r}")


failures: list[str] = []

# --- create: clean, custom base, labels + reviewers + follow-ups ----------
d = decide("state-clean.json")
assert_eq(d["decision"], "create", "clean decision", failures)
assert_eq(d["base"], "develop", "clean base", failures)
assert_eq(d["head"], "feat/new-feature", "clean head", failures)
assert_eq(d["title"], "Add new feature", "clean title", failures)
assert_eq(d["followups"], ["docs for new feature"], "clean followups", failures)
cmd = d["gh_command"] or ""
assert_eq(
    "develop" in cmd and "feat/new-feature" in cmd
    and "--label skill" in cmd and "--reviewer r1" in cmd
    and "--title-file" in cmd and "--body-file" in cmd,
    True, "clean gh_command", failures)
assert "_To be added._" in (d["body"] or ""), "clean body placeholder for empty testing"
assert "- [ ] docs for new feature" in (d["body"] or ""), "clean body follow-up checkbox"

# --- create: head == base -> stop -----------------------------------------
d = decide("state-same-branch.json")
assert_eq(d["decision"], "stop_same_branch", "same-branch decision", failures)
assert_eq(d["gh_command"], None, "same-branch gh_command", failures)

# --- create: head not ahead -> stop ---------------------------------------
d = decide("state-not-ahead.json")
assert_eq(d["decision"], "stop_no_ahead", "not-ahead decision", failures)

# --- create: gh not authenticated -> stop ---------------------------------
d = decide("state-no-gh.json")
assert_eq(d["decision"], "stop_no_gh", "no-gh decision", failures)
assert "gh auth login" in (d.get("reason") or ""), "no-gh reason"

# --- supplement: append to the same PR ------------------------------------
d = decide("state-supplement.json")
assert_eq(d["decision"], "supplement", "supplement decision", failures)
assert_eq(d["pr_number"], 57, "supplement pr_number", failures)
assert_eq(d["gh_command"], "gh pr edit 57 --body-file .pr-body",
          "supplement gh_command", failures)
assert "## Follow-ups" not in (d["body"] or ""), \
    "supplement body should not re-render the create-only follow-ups section"

# --- title normalization: derive from branch slug when nothing is given ----
state = {"mode": "create", "gh_authed": True, "base": "main",
         "head": "feat/a-b-c", "commit_ahead": 1}
title = guard.normalize_title("", "feat/a-b-c", None)
assert_eq(title, "A B C", "derive title from slug", failures)

# --- title normalization: keep an existing prefix, do not invent one -------
title = guard.normalize_title("feat(scope): something", "x", None)
assert_eq(title, "feat(scope): something", "keep prefix", failures)

# --- title normalization: cap at 72 chars ----------------------------------
long = "feat: " + "x" * 200
capped = guard.normalize_title(long, "x", None)
assert len(capped) <= guard.TITLE_MAX, "title cap enforced"
assert_eq(capped.endswith("…"), True, "title ellipsis", failures)

if failures:
    print("\nFAILURES:")
    for f in failures:
        print(" -", f)
    sys.exit(1)

print(f"all pr-create guard cases passed")
