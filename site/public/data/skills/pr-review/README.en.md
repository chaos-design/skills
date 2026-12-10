# PR Review

Reviews a GitHub pull request and returns actionable, severity-graded
findings. Bugs come first; structure, performance and behavior changes
follow. The same workflow also covers an uncommitted working-tree diff, a
single commit, or a branch diff. For a PR target the review runs as a
**closed loop by default**: the finished review is posted to the PR via
`gh`, then the P0/P1 findings are repaired on the head branch, verified,
pushed, and a short follow-up comment lists what was fixed. The phases are
**opt-out, not opt-in** — an explicit "只评审" / "不评论" / "不修复" (or
"just review", "no comment", "don't fix") disables the affected phase, and
a stated flag always beats the default.

## Install

```bash
npx skills add https://github.com/chaos-design/skills --skill pr-review
```

## What it does

| Input | Trigger | Result |
| --- | --- | --- |
| PR URL / number | "review `https://github.com/org/repo/pull/9`" | **Default closed loop:** review posted as a PR comment, then P0/P1 findings fixed on the head branch, verified, pushed, and closed with a follow-up comment |
| PR URL / number | "review `.../pull/9`，不评论" / "只修复不评论" | Phases run unless explicitly opted out: one-line flags disable comment and/or fix |
| PR URL / number | "review `.../pull/9`，只评审" | Review only: report stays in chat, nothing posted, nothing fixed |
| None (default) | "review my changes" | `git diff`, `git diff --cached` and untracked files, reviewed in place; no PR to comment on, fixes apply in place without a push |
| Commit hash | "review 4d97295" | `git show <hash>` |
| Branch | "review this branch against main" | `git diff <branch>...HEAD` |

The request is free-form: the target may sit in the same sentence as extra
instructions, so the skill extracts the target and any flags before running
anything. Silent request = full default pipeline; stated flag wins.

## Design

- **Diffs alone are not enough.** Every modified file is read in full — code
  that looks wrong in isolation may be correct given surrounding logic, and
  vice versa. The PR body is read for stated intent; a mismatch between
  intent and diff is itself a finding.
- **Certain or silent.** A finding is only reported after investigation.
  Hypothetical problems are not flagged; when something cannot be verified,
  the review says "not sure about X" instead of guessing.
- **Scenarios, not vibes.** Each finding names the exact inputs, environment
  or scenario required for the issue to arise, because the severity depends
  on them.
- **Plain comment, no verdicts.** The PR review is posted as one ordinary
  comment (`gh pr comment --body-file`); it never submits an approving or
  blocking review, leaving the merge decision with the maintainers.
- **Default on, opt-out.** For a PR target the comment and fix phases run
  unless the request says otherwise; a stated flag always beats the
default, and "只评审" / "just review" disables both phases.
- **Closed loop, scoped to the review.** The fix phase only repairs the
  P0/P1 findings this review flagged; P2 is touched only when named;
  pre-existing code outside the diff is untouched, and a fix that would
  require a design change beyond the PR's scope stops and asks instead of
  expanding. Every fix is verified before commit, and the follow-up
  comment claims only what was actually pushed.

## Usage

Reviews are triggered by asking, in any of the four modes:

```text
review https://github.com/org/repo/pull/9            # default: comment + fix P0/P1 closed loop
review https://github.com/org/repo/pull/9，不评论      # fix only; skip the PR comment
review https://github.com/org/repo/pull/9，不修复      # comment only; skip the fix phase
review https://github.com/org/repo/pull/9，只评审      # review only; report stays in chat
review https://github.com/org/repo/pull/9，把P2也修了  # default closed loop plus P2 fixes
review                              # uncommitted changes (default)
review 4d97295                      # a specific commit
review main...HEAD                  # branch diff against main
```

Findings are ordered by severity:

| Label | Meaning |
| --- | --- |
| **P0** | Blocking bug; breaks in a realistic scenario |
| **P1** | Likely bug or risky behavior change; needs a fix or confirmation |
| **P2** | Minor: structure, naming, maintainability |

Each finding references `path:line`, states what breaks, the exact scenario
required, and the suggested fix. The report ends with a one-line verdict:
counts per severity and whether the change can merge as-is.

## One-shot example

```text
review https://github.com/org/repo/pull/42
```

Report shape (illustrative):

> **P1** `src/lib/upstream.ts:31` — the 5-second `AbortSignal.timeout` is created
> but never passed to `fetch`, so a stalled upstream hangs until the platform
> default timeout instead of failing fast. Needs a wedged upstream to trigger;
> any request routed through a stalled proxy does it. Fix: `fetch(url, { signal })`.
>
> **P2** `src/lib/upstream.ts:12` — `MAX_RETRIES` is referenced only inside this
> module; the export is unnecessary. Drop it.
>
> Verdict: 0 P0 · 1 P1 · 1 P2 — mergeable after the P1 fix.

## Requirements

- `git` for diff modes; `gh` authenticated (`gh auth status`) for PR mode.
- Read access to the repository being reviewed; `gh pr checkout` for
  full-file PR context. The fix phase additionally needs write access to the
  PR's head branch (your own fork or a repo you are in) — without it, fixes
  are reported as blocked, not pushed.

## Non-goals

- It does not fix code beyond the findings this review flagged; the fix
  phase (default on for PR targets, opt-out) repairs P0/P1 — and P2 only
  when named — and stops there.
- It does not approve or block pull requests; the comments are advisory.
- It does not review pre-existing code outside the diff.

## License

Apache-2.0. See [`LICENSE`](https://github.com/chaos-design/skills/blob/main/skills/pr-review/LICENSE).

