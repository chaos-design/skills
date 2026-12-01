#!/usr/bin/env python3
"""pr-merge guard: the pure decision logic of the pr-merge pipeline.

This is the "no guessing" core of the skill, factored out so it can be run
without network or an authenticated `gh`. It takes a small JSON state (the PR
fields the pipeline reads, the user's variables, and the existing tags) and
emits the exact decisions a guarded merge would make: whether to proceed,
which gate stops it, which issues to close, whether to delete the branch, and
what tag to push. It is a guardrail, not the merge itself — it never touches
GitHub; the agent still runs the real `gh` commands.

Standard library only.

Usage:
    python3 pr_merge_guard.py --state state.json [--pretty]

The state JSON (see tests/pr-merge/state-*.json):
    {
      "pr": {
        "number": 42, "state": "open", "isDraft": false,
        "mergeable": "MERGEABLE", "mergeStateStatus": "CLEAN",
        "statusCheckRollup": [{"conclusion": "success"}, ...],
        "body": "Fixes #39\nCloses #7\nSee #12"
      },
      "variables": {"close_linked_issues": "safe", "delete_dev_branch": true,
                     "push_tag": true, "merge_strategy": "squash",
                     "head_repo_owned": true, "head_commit": "<sha>"},
      "tags": ["v1.4.0"]
    }

Exit codes: 0 when a decision (merge or stop) is produced, 1 on malformed
input, 2 when a state field the guard needs is missing.
"""

from __future__ import annotations

import argparse
import json
import re
import sys

# Closing keywords (lowercased stems) that mark a reference as "close this
# issue". A reference without one is never a close candidate.
_CLOSING = {"fix", "fixes", "fixed", "close", "closes", "closed",
            "resolve", "resolves", "resolved"}

# A reference is a closing keyword, optionally, then either `#N` or `/issues/N`.
_REF = re.compile(
    r"(?P<kw>\bfix(?:es|ed)?\b|\bclose(?:s|d)?\b|\bresolve(?:s|d)?\b)?"
    r"\s*"
    r"(?:#(?P<num_a>\d+)|/issues/(?P<num_b>\d+))",
    re.IGNORECASE,
)

_SEMVER = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)$")


def _stem(word: str) -> str:
    """Exact closing keyword, lowercased. The regex already captures the full
    word, so we match it against `_CLOSING` directly — no suffix stripping
    (which would over-trim 'closes' -> 'clo')."""
    return word.lower()


def parse_close_issues(body: str) -> dict:
    """Split the PR body's issue references into closing vs. bare.

    Returns {"close": [...], "ignore": [...], "candidates": [...]}. The
    closing list holds issue numbers referenced with a closing keyword;
    `ignore` holds numbers referenced with no keyword. `candidates` is the
    same as `close` — the ones an agent may auto-close in `safe` mode (the
    agent still verifies each is open first; a bare number is never here).
    """
    close, ignore = set(), set()
    for m in _REF.finditer(body or ""):
        num = m.group("num_a") or m.group("num_b")
        n = int(num)
        kw = m.group("kw")
        if kw and _stem(kw) in _CLOSING:
            close.add(n)
        else:
            ignore.add(n)
    close_sorted = sorted(close)
    return {
        "close": close_sorted,
        "ignore": sorted(ignore),
        "candidates": close_sorted,
    }


def next_tag(tags: list[str] | None, explicit: str | None = None) -> dict:
    """Derive the tag to push, or report that a decision is required.

    With an explicit `explicit`, that exact name is used. Otherwise the
    latest semver tag is bumped to the next patch. When there is no
    parseable latest tag, the guard returns action='ask' — it will not guess
    a first version.
    """
    if explicit:
        return {"action": "push", "name": explicit, "reason": "explicit tag_name"}
    if not tags:
        return {"action": "ask", "name": None,
                "reason": "no existing tag to derive from"}
    # newest by semver order when parseable, else last listed.
    parseable = []
    for t in tags:
        m = _SEMVER.match(t.strip())
        if m:
            parseable.append((int(m.group(1)), int(m.group(2)),
                             int(m.group(3)), t.strip()))
    if not parseable:
        return {"action": "ask", "name": None,
                "reason": "latest tag is not semver; derive manually"}
    parseable.sort()
    major, minor, patch, base = parseable[-1]
    prefix = "v" if base.startswith("v") else ""
    return {"action": "push", "name": f"{prefix}{major}.{minor}.{patch + 1}",
            "reason": f"next patch after {base}"}


def check_conflicts(mergeable: str) -> str:
    """The no-conflict gate. Returns pass / stop_conflict / stop_unknown."""
    if mergeable == "MERGEABLE":
        return "pass"
    if mergeable == "CONFLICTING":
        return "stop_conflict"
    return "stop_unknown"


def verify_mergeable(merge_state: str, rollup: list, strategy: str) -> str:
    """The verifiably-mergeable gate.

    A failing check conclusion blocks; pending checks are an ask; `BEHIND`
    is handled by rebase (rebase/squash strategies) or a stop (merge
    strategy). `CLEAN` passes.
    """
    if merge_state == "DIRTY":
        return "stop_conflict"
    if merge_state in ("UNSTABLE", "BLOCKED"):
        return "stop_blocked"
    if merge_state == "BEHIND":
        return "rebase_then_recheck" if strategy in ("rebase", "squash") \
            else "stop_behind_merge"
    for check in rollup or []:
        conclusion = str(check.get("conclusion", "")).lower()
        if conclusion in ("action_required", "failure", "timed_out", "startup_failure"):
            return "stop_failing_check"
        if conclusion in ("in_progress", "queued", "pending", "wait_and_continue"):
            return "ask_pending"
    if merge_state == "CLEAN":
        return "pass"
    return "stop_unknown_state"


def judge(pr: dict, merge_var: str) -> str:
    """Whether the pipeline proceeds to the gates at all.

    A merged/closed PR is stopped first, even under `force`: a second merge
    is physically impossible, so `force` never re-opens one. `force` only
    skips the draft / "is a merge wanted" judgment; the hard gates still run.
    """
    state = str(pr.get("state", "")).lower()
    if state in ("merged", "closed"):
        return "stop_merged"
    if merge_var == "force":
        return "proceed_force"
    if merge_var == "skip":
        return "skip"
    if pr.get("isDraft"):
        return "stop_draft"
    if state == "open":
        return "proceed"
    return "stop_unknown_state"


def decide(state: dict) -> dict:
    """Run every gate against the given state and return the decision bundle."""
    pr = state.get("pr") or {}
    variables = dict(state.get("variables") or {})
    variables.setdefault("close_linked_issues", "safe")
    variables.setdefault("delete_dev_branch", True)
    variables.setdefault("push_tag", True)
    variables.setdefault("merge_strategy", "squash")
    variables.setdefault("check_conflicts", True)
    variables.setdefault("verify_mergeable", True)
    strategy = variables.get("merge_strategy", "squash")

    decision: dict = {
        "pr_number": pr.get("number"),
        "judgement": judge(pr, variables.get("merge", "judge")),
    }

    # Stop early when the judgement says so. Fill the tidy-up fields with
    # their not-run markers so the decision bundle is total in every path.
    if decision["judgement"] in ("stop_merged", "stop_draft", "skip",
                                 "stop_unknown_state"):
        decision["merge_decision"] = "stop"
        decision["stop_reasons"] = [decision["judgement"]]
        decision["issues"] = {"skipped": True,
                              **parse_close_issues(str(pr.get("body", "")))}
        decision["branch_delete"] = "stop_unmerged"
        decision["tag"] = {"action": "skip", "name": None, "reason": "no merge"}
        return decision

    # Gate 1: conflicts.
    conflict = check_conflicts(str(pr.get("mergeable", "UNKNOWN")))
    decision["conflict_gate"] = conflict

    # Gate 2: verifiably mergeable.
    rollup = pr.get("statusCheckRollup") or []
    merge_state = str(pr.get("mergeStateStatus", "UNKNOWN")).upper()
    mergeab = verify_mergeable(merge_state, rollup, strategy) \
        if variables.get("verify_mergeable") else "pass"
    decision["mergeability_gate"] = mergeab

    # Only merge when the judgement says so and both gates passed.
    gates_pass = (conflict == "pass" and mergeab == "pass")
    if decision["judgement"] == "proceed" and gates_pass:
        decision["merge_decision"] = "merge"
    else:
        decision["merge_decision"] = "stop"
        reasons = []
        if conflict != "pass":
            reasons.append(f"conflict_gate:{conflict}")
        if mergeab not in ("pass",):
            reasons.append(f"mergeability_gate:{mergeab}")
        if decision["judgement"] == "proceed_force" and gates_pass:
            decision["merge_decision"] = "merge"  # force: merge once gates pass
            reasons = []
        decision["stop_reasons"] = reasons

    # Tidy-up steps only run after a successful merge.
    merged = decision["merge_decision"] == "merge"
    close_mode = variables.get("close_linked_issues", "safe")
    issues = parse_close_issues(str(pr.get("body", "")))
    if not merged:
        decision["issues"] = {"skipped": True, **issues}
    elif close_mode == "none":
        decision["issues"] = {"close": [], "ignore": issues["ignore"]}
    elif close_mode == "ask":
        decision["issues"] = {"ask": issues["candidates"],
                              "ignore": issues["ignore"]}
    else:  # safe: auto-close closing candidates; agent verifies each is open.
        decision["issues"] = {"close": issues["close"],
                              "ignore": issues["ignore"]}

    # Branch deletion.
    owned = bool(variables.get("head_repo_owned", True))
    if not merged:
        decision["branch_delete"] = "stop_unmerged"
    elif not variables.get("delete_dev_branch"):
        decision["branch_delete"] = "keep"
    elif not owned:
        decision["branch_delete"] = "stop_foreign"
    else:
        decision["branch_delete"] = "delete"

    # Tag.
    if not merged:
        decision["tag"] = {"action": "skip", "name": None,
                           "reason": "no merge"}
    elif not variables.get("push_tag"):
        decision["tag"] = {"action": "none", "name": None,
                           "reason": "push_tag=false"}
    else:
        tag = next_tag(state.get("tags"), variables.get("tag_name"))
        decision["tag"] = tag

    return decision


def main() -> int:
    parser = argparse.ArgumentParser(description="pr-merge guarded decision guard")
    parser.add_argument("--state", required=True,
                        help="path to the JSON state file")
    parser.add_argument("--pretty", action="store_true",
                        help="pretty-print the decision")
    args = parser.parse_args()

    try:
        with open(args.state, encoding="utf-8") as fh:
            state = json.load(fh)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"malformed state: {exc}", file=sys.stderr)
        return 1

    if "pr" not in state:
        print("state missing 'pr'", file=sys.stderr)
        return 2

    decision = decide(state)
    print(json.dumps(decision, indent=2 if args.pretty else None,
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
