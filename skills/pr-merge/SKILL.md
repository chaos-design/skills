---
name: pr-merge
description: >
  Drives a GitHub pull request through a safe merge, using the GitHub CLI
  (gh). It first judges whether a merge is actually warranted, checks that the
  branch is conflict-free, verifies the PR is genuinely mergeable (checks,
  branch up-to-date, no blocking state), merges it with a merge commit so the
  full commit history survives (never squash/rebase), then optionally closes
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

Reference: <https://cli.github.com/>.

## 0. Precondition: `gh` must be installed and authenticated

The whole pipeline runs through the GitHub CLI, so verify it exists and is
logged in **before** touching any PR state. This gate is fail-fast: nothing in
§1–§8 may start if it does not pass.

```bash
# 1. binary present?
command -v gh || { echo "gh is not installed — install it (https://cli.github.com/), then re-run"; exit 1; }
# 2. logged in to the right host?
gh auth status || { echo "gh is not authenticated — run 'gh auth login', then re-run"; exit 1; }
# 3. write scope for merges / branch deletes / tag pushes?
#    the destructive steps need the 'repo' scope; report it if missing.
scopes=$(gh auth status --json tokenScopes -q .tokenScopes | tr -d '[]"' | tr ',' ' ')
case " $scopes " in
  *" repo "*) : ;;
  *) echo "active token lacks the 'repo' scope; destructive steps are blocked" ;;
esac
```

- If `gh` is missing or unauthenticated, **stop here** and tell the user exactly
  how to fix it (install / `gh auth login`). Do not attempt the pipeline.
- A read-only token is enough for the read-only gates (§1–§4); the destructive
  steps (§5–§8) need `repo` scope. If the active token lacks it, report that
  the destructive steps are blocked and stop before performing them.
- Run `gh auth status` again at §1 so a login that dropped mid-run is caught
  before the first `gh pr view`.

## Pipeline

The complete flow, end to end. Every branch that leads to "STOP / ask" is a
safety stop: the pipeline halts and the decision is left to the user rather
than guessed.

```mermaid
flowchart TD
  P0{gh installed?} -- No --> S0[Stop: install gh]
  P0 -- Yes --> P1{gh authenticated?}
  P1 -- No --> S1[Stop: gh auth login]
  P1 -- Yes --> R[Resolve target PR: gh pr view]
  R --> J{Judge: open, not draft, merge wanted?}
  J -- Already merged/closed --> D1[Report state; tidy-up only if merge=skip]
  J -- Draft --> S2[Stop: not ready]
  J -- Proceed --> C{check_conflicts: mergeable?}
  C -- CONFLICTING --> S3[Stop: resolve conflicts]
  C -- UNKNOWN --> C2{Re-read once}
  C2 -- still unknown --> S4[Stop: do not merge blind]
  C -- MERGEABLE --> V{verify_mergeable: CI green, mergeStateStatus?}
  V -- failing check --> S5[Stop: report failing check]
  V -- pending check --> S6[Ask: wait or proceed]
  V -- BEHIND --> B[Sync head with base: git merge origin/base, normal push — never force]
  B --> C
  V -- CLEAN --> M[gh pr merge --merge]
  M --> I{close_linked_issues?}
  I -- safe --> I1[Auto-close only open issues with a closing keyword]
  I -- ask --> I2[List candidates and ask which to close]
  I -- none --> T
  I1 --> T{delete_dev_branch?}
  I2 --> T
  T -- false --> K[Keep head branch]
  T -- true --> T1{PR merged AND head branch owned?}
  T1 -- No --> S8[Stop: do not delete unmerged/foreign branch]
  T1 -- Yes --> T2[Delete head branch]
  K --> G{push_tag?}
  T2 --> G
  G -- false --> D[Done]
  G -- true --> G1{tag_name known or collision-free?}
  G1 -- collision/uncertain --> S9[Stop and ask]
  G1 -- Yes --> G2[State tag name + commit, then push tag]
  G2 --> D
```

## Variables

Read these out of the request; apply the default when a variable is not stated.
They travel in the same sentence as the trigger, e.g. "merge #42, keep the
branch, no tag".

| Variable | Default | Meaning |
| --- | --- | --- |
| `target` | current branch's open PR | The PR to process: a URL, a number, or omitted (derive from the current branch) |
| `merge` | judge | `judge` — decide from state whether a merge is warranted (the default); `force` — merge regardless of judgment once the hard gates pass; `skip` — run the tidy-up steps without merging |
| `check_conflicts` | `true` | Hard gate: refuse to merge when `mergeable` is `CONFLICTING` |
| `verify_mergeable` | `true` | Gate: confirm CI checks and `mergeStateStatus` allow a merge; when the branch is behind base, sync head with base via a plain merge (never force-push) |
| `close_linked_issues` | `safe` | `safe` — auto-close only issues referenced with a closing keyword (see §5); `none` — never close; `ask` — list candidates and ask before closing |
| `delete_dev_branch` | `true` | Delete the head branch after a successful merge |
| `push_tag` | `true` | Verify whether a tag should be pushed and, if so, push it (§7) |
| `tag_name` | auto-derive | Explicit tag; when omitted, derive it (§7) and confirm the choice |

The merge kind is **not** a variable: it is fixed to a merge commit (§5), so
the full commit history always survives the merge.

State the resolved variables back to the user in one line before the first
destructive step, so the run is auditable.

## Guard script (decide first, then act)

`scripts/pr_merge_guard.py` (Python 3.9+, standard library only) is the pure
decision logic of this pipeline: it reads a small JSON snapshot of the PR
state, your variables, and the existing tags, and prints the exact decision
— proceed / stop, which gate stopped it, which issues to close, whether to
delete the branch, and what tag to push. Run it **before** any `gh`
destructive command so the plan is fixed and auditable, then execute the real
`gh`/`git` commands for whatever it decided. It never touches GitHub itself.

```bash
G=skills/pr-merge/scripts/pr_merge_guard.py
# state-<case>.json holds { pr, variables, tags }; see tests/pr-merge/ for examples.
python3 $G --state state.json --pretty
```

The guard is deterministic and is what `tests/pr-merge/test_guard.py` and the
CI `pr-merge` job exercise. Read its `judgement`, `merge_decision`,
`issues`, `branch_delete`, and `tag` fields; each maps to a section below:

| Guard field | Maps to | Meaning of a non-pass value |
| --- | --- | --- |
| `judgement` | §2 | `stop_draft` / `stop_merged` / `skip` — do not merge |
| `conflict_gate` | §3 | `stop_conflict` / `stop_unknown` — do not merge |
| `mergeability_gate` | §4 | `stop_failing_check`, `ask_pending`, `stop_behind_merge` — the last: head is behind base; sync head with base via a plain merge, then re-run the gates |
| `issues.close` | §6 | auto-close these (re-check each is open); `issues.ignore` never closes |
| `branch_delete` | §7 | `delete` / `keep` / `stop_foreign` / `stop_unmerged` |
| `tag` | §8 | `action: push` with derived `name`, or `ask` / `none` |

When the guard says `ask`, `stop`, or `none`, do that — do not second-guess
it into a destructive action.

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
- `CONFLICTING` → stop. Report the conflict; the fix is to merge base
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
  - `BEHIND` → the head is behind base. Sync it the history-preserving way:
    `git fetch origin`, check out the head branch, `git merge
    origin/<base>`, then a normal `git push origin <head>` — never a rebase,
    never a force-push — then re-run §3. If that merge conflicts, stop and
    report; do not resolve on a guess.
  - `UNSTABLE`/`BLOCKED` → report the blocking reason and stop.

Only when both gates pass do you merge.

## 5. Merge

```bash
gh pr merge <n> --merge
```

The merge kind is fixed: a merge commit (`--merge`). This skill never uses
`--squash` or `--rebase` — squashing collapses the PR's commits into one and
rebase-merge rewrites them, both of which lose the commit trail. With a merge
commit, every original commit stays reachable on the base branch after the
merge, so earlier work remains findable in history. After a successful
merge,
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

## Safety & compliance

These are the non-negotiable guardrails that keep the pipeline from doing
something destructive or out of scope. They are **invariants**, not defaults:
a variable override can never waive one of them.

**Preconditions & authentication**
- §0 must pass: `gh` installed and `gh auth status` green, and the token
  carries `repo` scope before any destructive step. Missing scope → the
  destructive steps are blocked and reported, not bypassed.

**No guessing**
- No step merges, closes, deletes, or tags without passing its own check.
- A check that is ambiguous (`UNKNOWN`, pending CI, uncertain tag) **stops the
  pipeline and asks** — it never proceeds on a hunch.
- An issue is closed **only** on an explicit closing reference (`Fixes` /
  `Closes` / `Resolves`, or a confirmed `ask` candidate). A bare `#N`, "see
  #N", or a cross-link is never a close. "有疑问让用户决定."
- A tag is pushed only after its derived name and target commit are stated and
  unambiguous; a collision with an existing tag stops and asks.

**Ownership & data-loss protection**
- Destructive steps (§5–§8) run **only after a successful merge**.
- A development branch is deleted **only** when its PR is merged **and** the
  head branch is one you own or manage (or a fork you manage). An unmerged PR,
  or a branch on a foreign/cross-repo head, is never deleted.
- Never delete or rewrite the **base/protected** branch. A cross-repo head
  branch requires explicit confirmation before deletion.
- Never force-push a branch you do not own, and never force-push to `main` /
  a protected branch. Bringing a `BEHIND` head up to date is done with a
  plain `git merge` of base into head plus a normal push — never rebase +
  force-push.

**History preservation**
- The merge kind is a merge commit (`gh pr merge <n> --merge`), always.
  Squash and rebase merges are never used: they rewrite or collapse the PR's
  commits, and past commit records would no longer be findable on the base
  branch. This is an invariant, not a variable — no override waives it.

**Tag hygiene**
- Never move or delete an existing tag. Tags are forward-only; a collision
  halts the pipeline.

**Auditability**
- The resolved variable set is stated in one line **before** the first
  destructive step, and again in the final report, so every run is
  reconstructible. Every non-default choice is called out explicitly.

## One-shot example

Request: "merge #42 and tag it, keep the branch"

```text
variables: target=#42, merge=judge, check_conflicts=true, verify_mergeable=true,
           close_linked_issues=safe, delete_dev_branch=false,
           push_tag=true, tag_name=<auto>
```

> #42 is open, not a draft. `mergeable: MERGEABLE`, all checks green,
> `mergeStateStatus: CLEAN` → merged with a merge commit (`--merge`), so all
> commits stay in history. Body references `Fixes #39`
> (open) → auto-closed #39. No other closing references. Branch `feat/x` kept
> per your request. Latest tag `v1.4.0` → next patch `v1.4.1` on commit
> `<sha>` → tag `v1.4.1` pushed.
