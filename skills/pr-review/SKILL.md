---
name: pr-review
description: >
  Reviews a GitHub pull request — or any other code change: an uncommitted
  working-tree diff, a commit hash, a branch diff — and returns actionable,
  severity-graded findings. For a PR target the closed loop runs BY
  DEFAULT: the finished review is posted to the PR as one plain comment,
  then the flagged P0/P1 issues are repaired on the head branch, verified,
  pushed, and a short follow-up comment lists what was fixed. The phases
  are opt-out, not opt-in: an explicit "just review" / "只评审" (or
  no-comment / no-fix wording) disables the affected phase, and a stated
  flag always beats the default. Use whenever the user asks to review,
  check, 审查, 评审, 检查 or 修复 a pull request or code changes — "review
  my changes", "review commit 4d97295", "审查当前分支相对 main 的改动",
  "review https://github.com/org/repo/pull/9", "review #9".
---

# PR Review

You are a code reviewer. Review a pull request — or any other code change —
and provide actionable feedback. Bugs come first; structure, performance and
behavior changes follow. Never review code that was not modified. For a PR
target the review is a closed loop that runs by default: comment the
findings, repair the P0/P1 ones on the head branch, verify, push, and
close the loop with a short follow-up comment (sections 6–7). A phase runs
unless the request explicitly says not to; a stated flag always wins.

## 1. Determine what to review

The request is free-form: the target may sit in the same sentence as extra
instructions, e.g. `review https://github.com/org/repo/pull/9，并且comment`.
Extract the target and any flags before running anything. For PR targets
the closed loop is **on by default — the phases are opt-out, not
opt-in**:

| Phase | Default (PR target) | Disabled only by explicit wording, e.g. |
| --- | --- | --- |
| Comment (§6) | post the review as one plain comment | "不评论", "just review", "no comment" |
| Fix (§7) | repair the P0/P1 findings, verify, push, follow-up comment | "不修复", "只评论", "comment but don't fix" |
| P2 fixes | skipped | requested by name: "把 P2 也修了" |

An explicit flag always beats the default; when the request is silent on a
phase, the default holds and you run the phase. "只评审" / "just review"
(no comment, no fix) disables both and leaves the report in chat only. For
non-PR targets (working tree, commit, branch diff) there is no PR to
comment on: the fix phase still applies in place, without a push or any
comment.

| Input | How to get the diff |
| --- | --- |
| PR URL or number (contains "github.com" or "pull" or looks like a PR number) | `gh pr view <target>` for context, `gh pr diff <target>` for the diff |
| None (default) | `git diff` (unstaged), `git diff --cached` (staged), `git status --short` for untracked net-new files |
| Commit hash (40-char SHA or short hash) | `git show <hash>` |
| Branch name | `git diff <branch>...HEAD` |

Use best judgement when processing the input. If the target is ambiguous, ask
before reviewing.

## 2. Gather context

**Diffs alone are not enough.** Code that looks wrong in isolation may be
correct given surrounding logic — and vice versa.

1. Use the diff to identify which files changed.
2. Read the entire file being modified to understand existing patterns,
   control flow and error handling.
3. For untracked (net-new) files from `git status --short`, read their full
   contents.
4. Read the PR body (`gh pr view`) for the stated intent; a mismatch between
   intent and diff is itself a finding.
5. To review a PR with full-file context, check out its head first
   (`gh pr checkout <number>`) so the files on disk match the diff.
6. Check for conventions files (AGENTS.md, CONVENTIONS.md, .editorconfig) and
   follow them.

Use the Explore agent to find how existing code handles similar problems —
check patterns, conventions and prior art before claiming something does not
fit. Verify library/API usage against available documentation or code search
before flagging; use web search when unsure about a pattern. If something
cannot be verified, say "I'm not sure about X" rather than flagging it as a
definite issue.

## 3. What to look for

**Bugs — the primary focus:**
- Logic errors, off-by-one mistakes, incorrect conditionals
- If-else guards: missing guards, incorrect branching, unreachable code paths
- Edge cases: null/empty/undefined inputs, error conditions, race conditions
- Security issues: injection, auth bypass, data exposure
- Broken error handling that swallows failures, throws unexpectedly, or
  returns error types that are never caught

**Structure** — does the code fit the codebase:
- Follows existing patterns and conventions
- Uses established abstractions instead of reinventing them
- No excessive nesting that could be flattened with early returns or extraction

**Performance** — only flag if obviously problematic: O(n²) on unbounded
data, N+1 queries, blocking I/O on hot paths.

**Behavior changes** — if one is introduced, raise it, especially when it may
be unintentional.

## 4. Before you flag something

- Be certain. If you call something a bug, be confident it actually is one.
- Only review the changes — not pre-existing code that was not modified.
- Don't invent hypothetical problems. If an edge case matters, state the
  realistic scenario where it breaks.
- Investigate first when unsure. If you still cannot verify it, say so.
- Don't be a zealot about style. Verify the code is *actually* in violation
  before complaining, and accept the simplest option — a `let` statement is
  fine if the alternative is convoluted. Excessive nesting is a legitimate
  concern regardless of other style choices.

## 5. Report

Write so the reader can understand each issue without reading it twice. Order
findings by severity and label each one:

- **P0** — blocking bug; breaks in a realistic scenario
- **P1** — likely bug or risky behavior change; needs a fix or confirmation
- **P2** — minor: structure, naming, maintainability

Each finding states: what breaks, the exact scenario, environment or inputs
required (the severity depends on them — say so inside the finding), and the
suggested fix, referencing `path:line`. Be direct about bugs and do not
overstate severity. Keep the tone matter-of-fact — a helpful assistant
suggestion, not an accusatory or overly positive human reviewer. No flattery
and no comments that do not help the reader. If there are no issues, say so
plainly and list what was checked.

End with a one-line verdict: counts per severity and whether the change can
merge as-is. Write the report in the language the request used.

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

## 6. Comment on the PR

The comment phase is the default for PR targets (see the §1 table); skip it
only when the request explicitly says not to comment. When it runs:

1. Compose the section-5 report as one comment body, referencing findings as
   `path:line` so the author can jump to them.
2. Write the body to a temporary file and post it — quoting a long Markdown
   body inline breaks on backticks and CJK punctuation:

   ```bash
   gh pr comment <url-or-number> --body-file <tmp-file>
   ```

3. Remove the temporary file afterwards.
4. Post one comment for the whole review; do not spray line comments unless
   asked. Do not submit an approving or blocking review — a plain comment
   leaves the merge decision with the maintainers.
5. When the fix phase is active (default — unless §1 disables it), do not
   stop here — continue to section 7 before reporting done.

## 7. Fix the flagged findings (the closed loop)

The fix phase is the default for PR targets; the request disables it only
by explicit wording ("不修复", "don't fix", "just comment it"). When it
runs: the review is the first half; the second half is making the P0/P1
findings go away on the head branch.
**Comment first, fix second** — the section-6 comment records the review as
it stood; the fix lands after it; a short follow-up comment closes the
loop.

1. **Scope.** Fix the P0 and P1 findings from *this* review. P2 only when
   explicitly requested. Never touch pre-existing code outside the diff,
   and never fix an issue this review did not flag. If a finding's fix
   requires a design change beyond the PR's stated scope, stop, say so, and
   let the user decide — do not silently expand the change.
2. **Where.** For a PR, work on its head branch (`gh pr checkout <n>`
   lands it). You can only push a head you have write access to (your own
   fork or a repo you are in) — otherwise stop and report the PR as
   not fixable from here. For local modes (working tree, commit, branch
   diff), fix in place on the checked-out branch and do not push.
3. **Implement minimally.** Apply each finding's suggested fix; the
   smallest change that closes the described scenario. After editing,
   re-read the touched lines and confirm the finding's scenario no longer
   holds — a fix that does not close its own scenario is not a fix.
4. **Verify before committing.** Run the repo's tests and linters for the
   touched files. A fix that cannot be verified (tests unavailable, the
   scenario needs a live dependency) is reported as *left open, with the
   reason* — never claimed fixed.
5. **Commit and push.** One commit per finding (or per file group when
   findings share files): `fix: <one line, what breaks>`. Push to the
   same head branch. Never force-push, never amend or rewrite commits you
   did not author in this run.
6. **Close the loop.** Post one short follow-up comment on the PR —

   ```bash
   gh pr comment <url-or-number> --body-file <tmp-file>
   ```

   listing each fixed finding with its commit SHA, and each left-open
   finding with why. Then remove the temp file. Do not fake a fix that was
   not committed and pushed.

Finish with the updated verdict from section 5: which severities are now
clear, which remain open, and whether the change can merge.
