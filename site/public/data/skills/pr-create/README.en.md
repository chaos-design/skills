# PR Create

Opens a GitHub pull request quickly on top of a configurable base branch,
using the GitHub CLI (`gh`), and keeps it in a state that is safe to
supplement later. The **base branch is a variable** you can pass at call
time — `main` by default, or `develop`, or anything else. The result is a
clean, convention-compliant PR: a Conventional-Commit-style title and a
normalized body (Summary / Changes / Testing) plus a **Follow-ups
checklist** that is where the not-yet-done feature lives. When the real
work lands, the skill **appends to the same PR** rather than opening a new
one.

## Install

```bash
npx skills add https://github.com/chaos-design/skills --skill pr-create
```

## What it does

| Step | What it does | Variable (default) |
| --- | --- | --- |
| Resolve base | honor the named base, default `main` | `base` (`main`) |
| Guard head | head is not the same branch and is ahead of base | `head` (current branch) |
| Normalize title | Conventional-Commit style, one line, ≤72 chars, no invented work | `title` (derive) |
| Normalize body | Summary / Changes / Testing + Follow-ups checklist | `body` (template) |
| Create | `gh pr create --base <b> --head <h>` (+ draft/labels/reviewers) | `draft` / `labels` / `reviewers` |
| Supplement | append the real feature to the *same* PR, tick Follow-ups | `mode` (`create`), `pr_number` |

The request is free-form: the base and any overrides ride in the same
sentence, e.g. "open a PR against `develop`, I'll finish the docs later" —
the skill parses the variables first, states the resolved set back, then runs
the pipeline.

## Design

- **The base branch is an input, not an assumption.** Default `main`; an
  explicit base wins. A base that does not exist stops and asks — it never
  guesses.
- **No no-op PRs.** head == base, or head not ahead of base, both stop.
- **Honest placeholders.** An empty body section renders `_To be added._`,
  never fabricated detail; Follow-ups are the user's real not-yet-done
  items. That is what makes "fill in the feature later" safe.
- **Supplement, don't duplicate.** The concrete feature appends to the
  existing PR (ticking its Follow-ups boxes). A large new feature may be its
  own PR — the skill says so instead of silently folding it in.
- **Decide first, act second.** `scripts/pr_create_guard.py` computes the
  gate decisions and the exact `gh` command from a JSON snapshot before
  anything runs, so the plan is fixed and auditable.

## Usage

Trigger with a natural-language request that names a base (or omits it for
`main`) and any overrides:

```text
open a PR for this branch                          # base=main, head=current
open a PR against develop                          # base=develop
open a PR against develop, draft, label skill      # draft=true, labels=skill
快速基于 main 开一个 PR，稍后补功能             # base=main, followups filled in later
supplement the feature on #57                       # mode=supplement, pr_number=57
```

## The PR contract

Every body follows one template so reviews are comparable:

```markdown
## Summary
<what and why, one or two sentences>

## Changes
- <bullet per change>

## Testing
- <commands / manual steps, or "no tests yet — see Follow-ups">

## Follow-ups
- [ ] <not-yet-done feature>
```

Empty sections render a placeholder; Follow-ups is the extension point the
`supplement` mode ticks off.

## Defaults

Out of the box the skill: targets `main` (or the named base), uses the
current branch as head, opens a **ready** (non-draft) PR with a derived title,
and records any not-yet-done work as a Follow-ups checklist. All of these are
overridable in the request.

## Requirements

- `git`, and the `gh` CLI installed and authenticated (`gh auth status`),
  with the `repo` scope to create PRs.
- `scripts/pr_create_guard.py` runs on Python 3.9+ standard library only.

## Testing

The decision logic is covered by a deterministic, network-free gate test:

```bash
python3 -m py_compile skills/pr-create/scripts/*.py
python3 tests/pr-create/test_guard.py
```

`tests/pr-create/state-*.json` are branch/PR-state fixtures; `test_guard.py`
asserts the guard's exact decision for each (clean, same-branch, not-ahead,
missing-gh, supplement, custom base). The CI `pr-create` job in
`.github/workflows/validate-skills.yml` runs the same two steps.

## Non-goals

- It does not author the feature, run its CI, or resolve conflicts; those are
  prerequisites it checks for.
- It does not merge the PR — that is the `pr-merge` skill's job.
- It does not open a second PR when a supplement is what is wanted.

## License

Apache-2.0. See [`LICENSE`](https://github.com/chaos-design/skills/blob/main/skills/pr-create/LICENSE).

