---
name: pr-create
description: >
  Quickly opens a GitHub pull request on top of a configurable base branch
  using the GitHub CLI (gh), then lets you fill in the real feature later.
  The base branch is a variable you can pass at call time (default: main),
  so "open a PR against develop" just works. It opens a clean, convention-
  compliant PR — Conventional-Commit-style title, a normalized body with
  Summary / Changes / Testing sections and a Follow-ups checklist — that is
  safe to ship as a placeholder and safe to supplement. When you later add
  the concrete feature, it appends to the same PR rather than opening a new
  one. Use when the user asks to open / 建 / create a PR, 快速开一个 PR,
  基于 main / develop 提 PR, or 补充 PR 的功能说明.
---

# PR Create

You open a GitHub pull request fast, on a base branch you are told (or
default to `main`), and you keep it in a state that is genuinely
supplementable later. Two jobs, one pipeline:

1. **Create** — branch off `<base>`, make it a real open PR with a
   conventional title and a body whose empty slots are honest placeholders,
   not fabricated claims.
2. **Supplement** — once the real work is in, append it to the *same* PR's
   body (and the checklist) instead of opening a second PR.

The base branch is an input variable, not a hardcoded assumption: `create
against main` (default), `create against develop`, or an explicit base all
drive the same pipeline.

Reference: <https://cli.github.com/>.

## 0. Precondition: `gh` must be installed and authenticated

```bash
command -v gh || { echo "gh is not installed (https://cli.github.com/)"; exit 1; }
gh auth status || { echo "run 'gh auth login', then re-run"; exit 1; }
# creating a PR needs the 'repo' scope; report it if the token lacks it.
```

- If `gh` is missing or unauthenticated, **stop here** and tell the user
  exactly how to fix it. Nothing in §1–§5 may start without it.
- Creating a PR needs the `repo` scope. If the active token lacks it,
  report that creation is blocked.

## Pipeline

```mermaid
flowchart TD
  P0{gh installed?} -- No --> S0[Stop: install gh]
  P0 -- Yes --> P1{gh authed, repo scope?}
  P1 -- No --> S1[Stop: gh auth login]
  P1 -- Yes --> M{mode}
  M -- create --> B[Read base branch: base var, default main]
  B --> B1{head branch? current or given}
  B1 -- same as base --> S2[Stop: nothing to merge]
  B1 -- not ahead --> S3[Stop: commit/push first]
  B1 -- ahead --> T[Normalize title + body per spec]
  T --> C[gh pr create --base B --head H]
  C --> F[Record PR number + Follow-ups checklist]
  M -- supplement --> N{pr_number known?}
  N -- No --> S4[Stop: name the PR to supplement]
  N -- Yes --> A[Append feature to body + tick checklist]
  A --> E[gh pr edit <n> --body-file .pr-body]
  C --> D[Done: report number, base, follow-ups]
  E --> D
```

## Variables

Read these out of the request; apply the default when a variable is not
stated. They travel in the same sentence as the trigger.

| Variable | Default | Meaning |
| --- | --- | --- |
| `base` | `main` | The branch the PR merges **into**. The variable the user can override — "open against `develop`" sets `base=develop`. |
| `head` | current branch | The branch the PR merges **from**. Omit to use the checked-out branch. |
| `title` | derive | PR title. When omitted, derive it (§2) — never fabricate a feature you were not told. |
| `body` | normalized | PR body. Always built from the §3 template; missing sections render placeholders, not guesses. |
| `draft` | `false` | Open the PR as a draft. |
| `labels` | none | Comma-separated labels to attach. kebab-case, no spaces — the emitted `gh` command joins them unquoted. |
| `reviewers` | none | Comma-separated reviewers to request. Logins only, no spaces — the emitted `gh` command joins them unquoted. |
| `followups` | none | The not-yet-done work. Each becomes a `- [ ]` item under **Follow-ups** in the body. |
| `mode` | `create` | `create` opens a new PR; `supplement` appends to an existing one by `pr_number`. |
| `pr_number` | — | Required for `supplement`: the PR to append to. |

State the resolved variables back to the user in one line before running
`gh pr create`, so the run is auditable.

## Guard script (decide first, then act)

`scripts/pr_create_guard.py` (Python 3.9+, standard library only) is the pure
decision logic: it reads a small JSON state and emits the exact decision —
create / stop, the normalized title and body, the follow-ups checklist, and
the precise `gh` command to run. Run it **before** `gh pr create` so the plan
is fixed and auditable, then execute the command it produced. It never touches
GitHub.

```bash
G=skills/pr-create/scripts/pr_create_guard.py
python3 $G --state state.json --pretty
```

When the guard says `stop_*`, stop and do exactly that — do not second-guess
it into creating a PR against the wrong base or an empty head.

## 1. Resolve the base and head branches

The base is the variable to honor. Default `main`; an explicit `base` in the
request wins.

```bash
git fetch origin --quiet          # make sure the base ref exists locally
git branch --show-current          # head, when not named
git rev-list --count <base>..HEAD # must be >= 1 to open a meaningful PR
```

- `base` is a branch on this repository. Confirm it resolves
  (`git rev-parse --verify refs/heads/<base>` or `refs/remotes/origin/<base>`);
  if it does not, stop and ask which base was meant.
- `head` is the current branch when omitted.
- **Same branch → stop.** A PR whose head equals its base is a no-op.
- **Not ahead → stop.** If head has no commits past base, there is nothing to
  open; commit and push first.
- Never create a PR against a protected/long-lived branch unless that is what
  the request named (e.g. `main`, `develop`). A base that does not exist is a
  stop-and-ask, not a guess.

## 2. Normalize the title

The title is one line, Conventional-Commit-flavored, and never invents work.

- **Keep an existing prefix.** `feat: …`, `fix(scope): …` — if the request or
  the commit subject already carries one, preserve it.
- **Do not fabricate a scope/verb.** When nothing is given, fall back to the
  head branch's readable slug; do not invent a `feat` you were not told.
- **Cap at 72 characters**; collapse whitespace to one line.

`gh pr create --title "…"` — pass the normalized title explicitly rather than
letting `gh` default to the commit subject.

## 3. Normalize the body (the PR contract)

Every PR body is built from this fixed template so reviews are comparable:

```markdown
## Summary
<one or two sentences: what and why>

## Changes
- <bullet per user-visible or code change>

## Testing
- <commands / manual steps / "no tests yet — see Follow-ups">

## Follow-ups
- [ ] <not-yet-done feature, or a link to where it will land>
```

Rules:

- **Empty slot → placeholder, not a lie.** A section with no content renders
  `_To be added._`, never fabricated detail. The whole point of "fill in the
  feature later" is that the body says *honestly* it is not done yet.
- **Follow-ups is the extension point.** Each `followups` item becomes a
  `- [ ]` checkbox under Follow-ups. These are the concrete hooks that the
  `supplement` mode ticks off when the real work lands.
- **Supplement mode** appends new `## Changes` / `## Testing` lines and ticks
  the matching `- [ ]` boxes to `- [x]`; it does not open a new PR.

## 4. Create the PR

```bash
gh pr create \
  --base <base> --head <head> \
  --title "<normalized title>" \
  --body-file .pr-body \
  [--draft] [--label a,b] [--reviewer u,v]
```

- Write the body to `.pr-body` first — a multi-section Markdown body breaks
  when passed inline as `--body`. Delete the temp file after.
- Capture the printed PR URL and number; that number is what `supplement`
  needs later.
- Report: number, `base`, `head`, title, and the open Follow-ups.

## 5. Supplement the feature later

When the concrete feature is implemented, complete the *same* PR instead of
opening a new one:

```bash
gh pr view <n> --json body
# append to ## Changes / ## Testing; tick the now-done - [ ] items to - [x]
gh pr edit <n> --body-file .pr-body
```

- Re-read the current body first (it may have been edited by a reviewer).
- Only tick a Follow-ups box when the work is actually done and verifiable;
  leaving it `- [ ]` with a note is fine, faking `- [x]` is not.
- If the supplement is a sizable follow-on, it may instead be its own PR —
  state that to the user; do not silently fold a large feature into a
  placeholder PR.

## Safety & compliance

- **No guessing the base.** An unknown or nonexistent `base` stops and asks;
  the default is `main` only when nothing was stated.
- **Never open a no-op PR.** head == base, or head not ahead of base, both
  stop.
- **No fabricated PR content.** Empty body sections are placeholders;
  Follow-ups are the user's not-yet-done items, not invented features.
- **One PR per logical change.** Supplementing the real feature goes on the
  existing PR; a large new feature may warrant its own PR (say so).
- **Never touch a protected/base branch directly.** You only ever open or
  edit a PR; you do not push to `main` or force anything here.
- **Auditability.** The resolved variable set is stated before `gh pr
  create` and repeated in the final report.

## One-shot example

Request: "quickly open a PR against `develop` for the new feature, I'll
finish the docs later"

```text
variables: mode=create, base=develop, head=feat/new-feature, title=<derive>,
           draft=false, labels=none, reviewers=none,
           followups=["docs for new feature"]
```

> `develop` resolves; head is 3 commits ahead. Title `Add new feature`.
> Body: Summary + Changes filled; Testing `_To be added._`;
> Follow-ups `- [ ] docs for new feature`.
> `gh pr create --base develop --head feat/new-feature` → PR #57.
> When docs land: `gh pr edit 57` appends Testing and ticks the docs box.
