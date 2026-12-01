---
name: pr-merge
description: >
  Drives a GitHub pull request through a safe merge, using the GitHub CLI
  (gh). It first judges whether a merge is actually warranted, checks that the
  branch is conflict-free, verifies the PR is genuinely mergeable (checks,
  branch up-to-date, no blocking state), merges it, then optionally closes
  linked issues (only explicit closing references — never guessing), deletes
  the development branch, and pushes a release tag. Every behavior is a
  configurable variable with a sensible default. Use when the user asks to
  merge a PR, 合并 PR / 合入, finish a PR, close its issues, delete the dev
  branch, or cut a tag — "merge this PR", "把 #42 合入并打 tag", "finish this
  pull request".
---

# PR Merge

You run a guarded merge pipeline for one GitHub pull request, entirely through
the GitHub CLI (`gh`). The pipeline is: judge → gate → merge → tidy up
(issues, branch, tag). Every destructive step is behind a variable that has a
safe default; the user can override any of them in the same request.

The whole point is that nothing merges, closes, deletes, or tags on a guess.
Conflicts, CI, linked issues, branch deletion, and tags each have an explicit
check and a default; when a check is ambiguous, you stop and ask instead of
proceeding.

Reference: <https://cli.github.com/>. `gh auth status` must pass before any
step.

## Variables

Read these out of the request; apply the default when a variable is not stated.
They travel in the same sentence as the trigger, e.g. "merge #42, keep the
branch, no tag".

| Variable | Default | Meaning |
| --- | --- | --- |
| `target` | current branch's open PR | The PR to process: a URL, a number, or omitted (derive from the current branch) |
| `merge` | judge | `judge` — decide from state whether a merge is warranted (the default); `force` — merge regardless of judgment once the hard gates pass; `skip` — run the tidy-up steps without merging |
| `check_conflicts` | `true` | Hard gate: refuse to merge when `mergeable` is `CONFLICTING` |
| `verify_mergeable` | `true` | Gate: confirm CI checks and `mergeStateStatus` allow a merge; rebase when the branch is behind base |
| `merge_strategy` | `squash` | `squash`, `rebase`, or `merge` |
| `close_linked_issues` | `safe` | `safe` — auto-close only issues referenced with a closing keyword (see §5); `none` — never close; `ask` — list candidates and ask before closing |
| `delete_dev_branch` | `true` | Delete the head branch after a successful merge |
| `push_tag` | `true` | Verify whether a tag should be pushed and, if so, push it (§7) |
| `tag_name` | auto-derive | Explicit tag; when omitted, derive it (§7) and confirm the choice |

State the resolved variables back to the user in one line before the first
destructive step, so the run is auditable.

## 1. Resolve the target PR

```bash
gh auth status                     # must be logged in
gh pr view --json number,url,title,state,isDraft,headRefName,baseRefName,headRepository
```

- When `target` is a URL or number, use `gh pr view <target> --json ...`.
- When `target` is omitted, resolve the open PR of the current branch
  (`git branch --show-current` then `gh pr view` in that repo).
- If no open PR is found for the current branch and none was named, stop and
  ask which PR to process. Do not guess.

## 2. Judge whether to merge

This is the `merge` variable in its default `judge` mode. From the PR's state,
decide whether a merge is actually wanted and possible:

- Already `MERGED`/`CLOSED` → stop, report the state, run tidy-up only if
  `merge=skip` was intended; do not attempt a second merge.
- `isDraft: true` → not ready; report it and stop before merging.
- The request never asked for a merge, only for tidy-up → set the effective
  mode to `skip`.
- The request asked for a merge and the PR is open and not a draft → proceed.

With `merge=force` you still run the hard gates (§3, §4); `force` only removes
the judgment step, not the safety checks.

## 3. Gate: no conflicts (`check_conflicts`)

```bash
gh pr view <n> --json mergeable,mergeCommitStatus,headRefOid
```

- `mergeable: MERGEABLE` → pass.
- `CONFLICTING` → stop. Report the conflict; the fix is to rebase/merge base
  into the head branch and resolve, which is out of scope here. Do not merge.
- `UNKNOWN` → refresh and re-read once; if still unknown, treat as a failure
  and stop rather than merging blind.

## 4. Gate: verifiably mergeable (`verify_mergeable`)

```bash
gh pr view <n> --json statusCheckRollup,mergeStateStatus
```

- Inspect `statusCheckRollup`: any check with a failing conclusion blocks the
  merge. Pending checks are a soft block — report them and ask whether to wait
  or proceed.
- `mergeStateStatus`:
  - `CLEAN` → mergeable.
  - `DIRTY` → conflicts; stop (matches §3).
  - `BEHIND` → the head is behind base. With `merge_strategy: rebase` or
    `squash`, rebase the head onto base, resolve any conflicts, force-push the
    head (non-bare repo, own branch only), then re-run §3. For `merge`, report
    that the PR must be brought up to date and stop if it cannot be.
  - `UNSTABLE`/`BLOCKED` → report the blocking reason and stop.

Only when both gates pass do you merge.

## 5. Merge

```bash
gh pr merge <n> --<merge_strategy>
```

Use the `merge_strategy` variable (`squash` default). After a successful merge,
record the merge result; the tidy-up steps in §6–§8 only run on a successful
merge, never on a stopped pipeline.

## 6. Close linked issues (`close_linked_issues`)

Pull the PR body and pull only the references that are genuine closing
keywords:

```bash
gh pr view <n> --json body
# scan the body for: (fix|close|resolve)(s)?\s+#(\d+)   and   .../issues/(\d+) with a keyword
```

Then, per candidate issue:

```bash
gh issue view <issue> --json state,title
```

- `close_linked_issues=safe` (default): auto-close **only** when the reference
  carries a closing keyword (`Fixes`, `Closes`, `Resolves`) **and** the issue
  is open **and** it is clearly the issue this PR addresses. GitHub usually
  auto-closes these on merge, so re-check state first — only `close` the ones
  still open: `gh issue close <issue> --comment "Merged in #<n>"`.
- A plain reference with no closing keyword (`"see #12"`, `#345` alone) is **not**
  a close candidate. Never close one on a guess.
- `close_linked_issues=none`: do nothing.
- `close_linked_issues=ask`, or any candidate you are not certain about: list
  each candidate (issue number + title + the exact reference that matched) and
  ask the user which to close. "有疑问让用户决定" — when in doubt, ask; do not
  close.

Report which issues were closed, skipped, and flagged for the user.

## 7. Delete the development branch (`delete_dev_branch`)

Default `true`. Delete the head branch so it does not linger.

```bash
gh pr view <n> --json headRefName,headRepository
gh api -X DELETE "repos/{owner}/{repo}/git/matching-refs/heads/{head_ref}"
```

- If `delete_dev_branch` is `false`, skip and report the branch was kept.
- Only delete a branch on the head repository when you own it or it is a fork
  you manage; if `headRepository` differs from the base repo, confirm before
  deleting a cross-repo branch.
- Run this **after** the merge so the PR still resolves; a branch deletion on
  an unmerged PR is a data-loss risk — never delete a branch the PR has not
  been merged.

## 8. Push a tag (`push_tag`)

Default `true`. First verify a tag is actually warranted, then push it.

```bash
git fetch --tags --quiet
git tag --sort=-v:refname | head -1        # latest tag, if any
```

- If `push_tag` is `false`, skip and say no tag was pushed.
- When `tag_name` is omitted, auto-derive it: bump the latest semver tag
  (`vMAJOR.MINOR.PATCH` → next patch by default; a `feat!`/breaking PR or a
  release branch like `release/v*` justifies a higher bump — state your choice).
- Before pushing, tell the user the exact tag name and the commit it will
  point at. If you are uncertain which version to use, ask rather than guess.
- Push:

```bash
git tag <tag_name> <head_commit>
git push origin <tag_name>
```

Do not move or delete an existing tag; if the derived name collides with an
existing tag, stop and ask.

## Safety rules

- No step merges, closes, deletes, or tags without passing its own check.
- Destructive steps (§6–§8) run only after a successful merge.
- A branch is deleted only after its PR is merged.
- An issue is closed only on an explicit closing reference (or when the user
  confirms in `ask` mode); a bare `#N` is never a close.
- Never force-push, rewrite tags, or delete a base/protected branch.
- Every non-default choice of variable is stated to the user before it happens.

## One-shot example

Request: "merge #42 and tag it, keep the branch"

```text
variables: target=#42, merge=judge, check_conflicts=true, verify_mergeable=true,
           merge_strategy=squash, close_linked_issues=safe, delete_dev_branch=false,
           push_tag=true, tag_name=<auto>
```

> #42 is open, not a draft. `mergeable: MERGEABLE`, all checks green,
> `mergeStateStatus: CLEAN` → merged (squash). Body references `Fixes #39`
> (open) → auto-closed #39. No other closing references. Branch `feat/x` kept
> per your request. Latest tag `v1.4.0` → next patch `v1.4.1` on commit
> `<sha>` → tag `v1.4.1` pushed.
