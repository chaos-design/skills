#!/usr/bin/env python3
"""Behavioral gate test for the pr-merge guard.

Each fixture in this folder is a JSON snapshot of a PR + variables + tags.
The guard's `decide()` must return the exact decisions a guarded merge would
make. These are real, deterministic assertions over the guard's decision logic
(no network, no `gh`); they are what the CI `pr-merge` job runs.

Run:
    python3 tests/pr-merge/test_guard.py
Exit 0 when every assertion holds, 1 otherwise.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
GUARD = Path(__file__).resolve().parents[2] / "skills" / "pr-merge" / "scripts" / "pr_merge_guard.py"

spec = importlib.util.spec_from_file_location("pr_merge_guard", GUARD)
guard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(guard)


def decide(fixture: str) -> dict:
    import json

    state = json.loads((HERE / fixture).read_text(encoding="utf-8"))
    return guard.decide(state)


def assert_eq(actual, expected, label: str, failures: list) -> None:
    if actual != expected:
        failures.append(f"{label}: expected {expected!r}, got {actual!r}")


# (fixture, judgement, merge_decision, issues_close, branch_delete, tag_name,
#  extra_checks)
# extra_checks may assert: "ignore" (issue numbers), "close_mode",
# "branch_delete", or "mergeability_gate".
CASES = [
    # Clean PR: proceeds to merge, closes only the closing references
    # (Fixes #39, Closes #7); bare #12 and cross-link /issues/54 are ignored.
    ("state-clean.json", "proceed", "merge",
     [7, 39], "delete", "v1.4.1",
     {"ignore": [12, 54]}),
    # Conflict: both gates stop, no tidy-up, no tag.
    ("state-conflicting.json", "proceed", "stop",
     None, "stop_unmerged", None, {}),
    # Pending CI check: stop and ask, no merge.
    ("state-pending-check.json", "proceed", "stop",
     None, "stop_unmerged", None, {}),
    # Foreign head repo: merges (gates pass) but refuses to delete the branch.
    ("state-foreign-branch.json", "proceed", "merge",
     [21], "stop_foreign", "v1.4.1", {}),
    # Draft PR: judged not ready, no merge.
    ("state-draft.json", "stop_draft", "stop",
     None, "stop_unmerged", None, {}),
    # Already merged: judged merged, no second merge.
    ("state-already-merged.json", "stop_merged", "stop",
     None, "stop_unmerged", None, {}),
    # Force on an already-merged PR: the no-second-merge invariant holds even
    # under force, so it still stops at the merged judgement.
    ("state-force-merged.json", "stop_merged", "stop",
     None, "stop_unmerged", None, {}),
    # Opt-out: no issue close, branch kept, explicit tag name used.
    ("state-opt-out.json", "proceed", "merge",
     None, "keep", "v2.0.0",
     {"branch_delete": "keep", "close_mode": "none"}),
    # Behind base: no merge, no tidy-up; the guard stops with
    # stop_behind_merge — the head syncs with base via a plain merge commit
    # (never rebase/squash) and the gates re-run.
    ("state-behind.json", "proceed", "stop",
     None, "stop_unmerged", None,
     {"mergeability_gate": "stop_behind_merge"}),
]

failures: list[str] = []

for fixture, judgement, merge_decision, close, branch, tag_name, extra in CASES:
    d = decide(fixture)
    assert_eq(d["judgement"], judgement, f"{fixture} judgement", failures)
    assert_eq(d["merge_decision"], merge_decision,
               f"{fixture} merge_decision", failures)

    if close is None:
        # no issue-close assertions (stop / none modes).
        pass
    else:
        assert_eq(d["issues"].get("close"), close,
                  f"{fixture} issues.close", failures)

    assert_eq(d["branch_delete"], branch, f"{fixture} branch_delete", failures)
    assert_eq(d["tag"].get("name"), tag_name, f"{fixture} tag.name", failures)

    # optional extra field checks.
    if "ignore" in extra and close is not None:
        assert_eq(d["issues"].get("ignore"), extra["ignore"],
                  f"{fixture} issues.ignore", failures)
    if "close_mode" in extra:
        # opt-out with close_linked_issues=none: no close list, no ask.
        assert_eq(d["issues"].get("close"), [],
                  f"{fixture} none-mode close list", failures)
        assert_eq(d["issues"].get("ask"), None,
                  f"{fixture} none-mode ask", failures)
    if "mergeability_gate" in extra:
        assert_eq(d.get("mergeability_gate"), extra["mergeability_gate"],
                  f"{fixture} mergeability_gate", failures)

    print(f"ok {fixture}: judgement={judgement} merge={merge_decision} "
          f"branch={branch} tag={tag_name}")

if failures:
    print("\nFAILURES:")
    for f in failures:
        print(" -", f)
    sys.exit(1)

print(f"\nall {len(CASES)} guard cases passed")
