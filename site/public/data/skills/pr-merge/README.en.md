# PR Merge

Drives a GitHub pull request through a guarded merge using the GitHub CLI
(`gh`). It judges whether a merge is actually warranted, gates on a
conflict-free and verifiably-mergeable PR, merges it, then optionally closes
linked issues, deletes the development branch, and pushes a release tag.
Every behavior is a configurable variable with a safe default; when any check
is ambiguous the skill stops and asks instead of guessing.

## Install

```bash
npx skills add https://github.com/chaos-design/skills --skill pr-merge
```

## What it does

| Step | What it checks | Variable (default) |
| --- | --- | --- |
| Judge | PR is open, not a draft, and a merge is actually wanted | `merge` (`judge`) |
| Conflict gate | `mergeable` is `MERGEABLE`, not `CONFLICTING` | `check_conflicts` (`true`) |
| Mergeability gate | CI checks pass, `mergeStateStatus` clean/behind handled | `verify_mergeable` (`true`) |
| Merge | merge commit (`gh pr merge --merge`); never squash/rebase | fixed invariant |
| Close issues | only explicit closing references, open issues | `close_linked_issues` (`safe`) |
| Delete branch | delete the head branch after merge | `delete_dev_branch` (`true`) |
| Push tag | verify a tag is warranted, then push it | `push_tag` (`true`) |

The request is free-form: the target and any overrides ride in the same
sentence, e.g. "merge #42, keep the branch, no tag" — the skill parses the
variables first, states the resolved set back to the user, then runs the
pipeline.

## Design

- **No step runs on a guess.** Each destructive step has its own check and
  default; an ambiguous check stops the pipeline and asks.
- **Conflicts and CI are hard gates.** A `CONFLICTING` or blocked PR is never
  merged. A `BEHIND` PR is synced with base via a plain merge commit (never
  rebase or force-push) before the merge proceeds.
- **History always survives.** The merge kind is fixed to a merge commit:
  squash and rebase merges are never used, so every original commit stays
  reachable on the base branch after the merge. This is an invariant, not a
  variable.
- **Issues close only on closing keywords.** A bare `#N` reference is never a
  close; a `Fixes`/`Closes`/`Resolves` reference is auto-closed in the default
  `safe` mode, and uncertain candidates are listed for the user to decide
  (`ask` mode) — the skill never closes an issue on a hunch.
- **Branches are deleted only after their PR is merged.** Deleting a branch
  whose PR has not merged is treated as data loss and is refused.
- **Tags are verified, not assumed.** The derived tag name and the commit it
  points at are stated before pushing; a collision with an existing tag stops
  and asks.
- **Decide first, act second.** The `scripts/pr_merge_guard.py` helper
  computes every gate decision from a JSON snapshot of the PR state + your
  variables before any `gh` command runs, so the plan is fixed and auditable;
  the skill never second-guesses the guard's `stop` / `ask` / `none`
  decisions into destructive action.

## Usage

Trigger with a natural-language request that names a PR (or omits it to target
the current branch's open PR) and any variable overrides:

```text
merge this PR                          # judge + gate + merge, then defaults: close safe issues, delete branch, push tag
merge #42                              # same, for an explicit PR number
merge #42, keep the branch              # delete_dev_branch=false
merge #42, no tag                       # push_tag=false
merge #42 and tag v2.0.0               # explicit tag_name
force merge #42, close linked issues    # merge=force, close_linked_issues=ask
```

## Defaults

Out of the box the skill: judges before merging, refuses conflicts and failing
checks, merges with a **merge commit** (full commit history preserved),
auto-closes only explicitly-closing linked
issues, **deletes the development branch**, and **pushes the next patch
release tag**. Any of these can be overridden in the request, except the
merge kind — history preservation is an invariant, not a variable.

## Requirements

- `git`, and the `gh` CLI installed and authenticated (`command -v gh` then
  `gh auth status`) — the pipeline's precondition (§0). The read-only gates
  need only read access; merges, branch deletes, and tag pushes need the
  `repo` token scope and write access.
- The head branch being deleted must be one you own or manage.
- `scripts/pr_merge_guard.py` runs on Python 3.9+ standard library only.

## Testing

The decision logic is covered by a deterministic, network-free gate test:

```bash
python3 -m py_compile skills/pr-merge/scripts/*.py
python3 tests/pr-merge/test_guard.py
```

`tests/pr-merge/state-*.json` are PR-state fixtures; `test_guard.py` asserts
the guard's exact decision for each (clean, conflicting, pending-check,
foreign-branch, behind-base, draft, already-merged, opt-out). The CI `pr-merge` job in
`.github/workflows/validate-skills.yml` runs the same two steps.

## Non-goals

- It does not author the PR, run its CI, or resolve the conflicts itself;
  those are prerequisites it checks for.
- It does not move or delete existing tags, rewrite history, or touch
  protected/base branches.
- It does not close issues it is not certain about — those are reported for the
  user to decide.

## License

Apache-2.0. See [`LICENSE`](https://github.com/chaos-design/skills/blob/main/skills/pr-merge/LICENSE).

