#!/usr/bin/env python3
"""pr-create guard: the pure decision logic of the pr-create pipeline.

Factored out so it runs without network or an authenticated `gh`. It takes a
small JSON state (the branch fields the pipeline reads, the user's
variables, and the PR context) and emits the exact decisions a guarded PR
creation would make: whether to create, which gate stops it, the normalized
PR title, the normalized body, the follow-up checklist, and the exact `gh`
command to run. It is a guardrail, not the creation itself — it never touches
GitHub; the agent still runs the real `gh` command.

Standard library only.

Usage:
    python3 pr_create_guard.py --state state.json [--pretty]

The state JSON (see tests/pr-create/state-*.json):
    {
      "mode": "create",
      "gh_authed": true,
      "base": "main",
      "head": "feat/pr-create-skill",
      "commit_ahead": 3,
      "title": "add pr-create skill",
      "summary": "…",
      "changes": ["…"],
      "testing": ["…"],
      "draft": false,
      "labels": ["skill"],
      "reviewers": [],
      "followups": ["document the supplement flow"],
      "pr_number": null
    }

Exit codes: 0 when a decision is produced, 1 on malformed input, 2 when a
state field the guard needs is missing.
"""

from __future__ import annotations

import argparse
import json
import re
import sys

# Title cap: 72 chars is the conventional max for a scannable PR title.
TITLE_MAX = 72


def normalize_title(title: str, head: str, commit_subject: str | None) -> str:
    """Produce the PR title.

    Priority: an explicit `title` (trimmed, single line, capped) > the
    commit subject > a slug derived from the head branch. We do not
    fabricate a conventional-commit prefix when none is present.
    """
    candidate = (title or "").strip()
    # collapse all whitespace (newlines included) to single spaces — a
    # title is one line.
    candidate = re.sub(r"\s+", " ", candidate) if candidate else ""
    if not candidate:
        candidate = (commit_subject or "").strip()
    if not candidate:
        # last resort: a readable slug from the branch name. `feat/a-b-c`
        # -> `A b c`. Never invent a verb we were not given.
        slug = head.split("/", 1)[-1] if head else ""
        candidate = re.sub(r"[-_]+", " ", slug).strip().title()
    candidate = candidate.strip()
    # a title is not a sentence: drop a single trailing period.
    candidate = candidate.rstrip(".")
    if len(candidate) > TITLE_MAX:
        candidate = candidate[: TITLE_MAX - 1].rstrip() + "…"
    return candidate


def _section(heading: str, lines: list[str]) -> str:
    body = [f"## {heading}"]
    body.extend(lines if lines else ["_To be added._"])
    return "\n".join(body)


def normalize_body(
    summary: str | None,
    changes: list[str] | None,
    testing: list[str] | None,
    followups: list[str] | None,
) -> str:
    """Build the normalized PR body.

    Fixed sections keep every PR reviewable the same way: Summary, Changes,
    Testing, and a Follow-ups checklist that is where un-finished features
    live. Empty sections render a placeholder rather than a dangling heading.
    """
    parts = [
        _section("Summary", (summary or "").splitlines() or ["_To be added._"]),
        _section("Changes", changes or []),
        _section("Testing", testing or []),
    ]
    if followups:
        parts.append(_section("Follow-ups", [f"- [ ] {f}" for f in followups]))
    return "\n\n".join(parts) + "\n"


def gate(state: dict, mode: str) -> dict:
    """Return the stop decision, or None when the hard gates pass."""
    if not state.get("gh_authed"):
        return {"decision": "stop_no_gh",
                "reason": "gh is not authenticated; run `gh auth login`"}
    if mode == "create":
        base = (state.get("base") or "main").strip()
        head = (state.get("head") or "").strip()
        if not head:
            return {"decision": "stop_no_head",
                    "reason": "no head branch given and none is checked out"}
        if head == base:
            return {"decision": "stop_same_branch",
                    "reason": f"head and base are both `{head}`; nothing to merge"}
        ahead = state.get("commit_ahead")
        if ahead is None or ahead <= 0:
            return {"decision": "stop_no_ahead",
                    "reason": "head is not ahead of base; commit and push first"}
    if mode == "supplement":
        num = state.get("pr_number")
        if num in (None, "", 0):
            return {"decision": "stop_no_pr",
                    "reason": "a supplement needs an existing PR number"}
    return None


def build_command(mode: str, state: dict) -> str:
    """The exact `gh` command the agent should run for this decision."""
    base = (state.get("base") or "main").strip()
    if mode == "create":
        head = state.get("head") or "<current>"
        bits = ["gh pr create", f"--base {base}", f"--head {head}"]
        if state.get("draft"):
            bits.append("--draft")
        labels = state.get("labels") or []
        if labels:
            bits.append(f'--label {",".join(labels)}')
        reviewers = state.get("reviewers") or []
        if reviewers:
            bits.append(f'--reviewer {",".join(reviewers)}')
        bits.append("--title-file .pr-title --body-file .pr-body")
        return " ".join(bits)
    # supplement: `gh pr edit` REPLACES the whole body — it does not append.
    # `.pr-body` must be the merge of the PR's current body (re-read via
    # `gh pr view <n> --json body`, it may have been edited by reviewers)
    # with the new Summary / Changes / Testing content and the now-done
    # Follow-ups boxes ticked. The guard's supplement `body` is only the
    # fresh template skeleton; it never contains the existing content.
    num = state.get("pr_number")
    return f"gh pr edit {num} --body-file .pr-body"


def decide(state: dict) -> dict:
    """Run the gates and emit the full decision bundle for one request."""
    mode = state.get("mode", "create")
    stop = gate(state, mode)
    if stop:
        bundle = dict(stop)
        # total bundle: fill the fields that did not run.
        bundle.setdefault("title", None)
        bundle.setdefault("body", None)
        bundle.setdefault("followups", list(state.get("followups") or []))
        bundle.setdefault("gh_command", None)
        bundle.setdefault("mode", mode)
        return bundle

    title = normalize_title(state.get("title"), state.get("head") or "",
                            state.get("commit_subject"))
    followups = list(state.get("followups") or [])
    # Supplement mode appends to the existing PR body; it does not re-render
    # the full template (including the Follow-ups section), so pass no
    # follow-ups there. Create mode is where Follow-ups is introduced.
    body = normalize_body(
        state.get("summary"),
        state.get("changes"),
        state.get("testing"),
        followups if mode == "create" else None,
    )
    return {
        "mode": mode,
        "decision": "create" if mode == "create" else "supplement",
        "title": title,
        "body": body,
        "followups": followups,
        "gh_command": build_command(mode, state),
        "base": state.get("base") or "main",
        "head": state.get("head") if mode == "create" else None,
        "pr_number": state.get("pr_number") if mode == "supplement" else None,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="pr-create guarded decision guard")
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

    if "mode" not in state and not any(k in state for k in ("base", "head", "pr_number")):
        print("state has no mode and no branch fields", file=sys.stderr)
        return 2

    decision = decide(state)
    print(json.dumps(decision, indent=2 if args.pretty else None,
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
