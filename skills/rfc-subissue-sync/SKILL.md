---
name: rfc-subissue-sync
description: >
  Keeps an RFC umbrella issue's body in sync with its native GitHub
  sub-issues. Audits drift between the live sub-issue list and the body's
  append-only mirror sections (meta count line, capability map, tracking
  table, tickable task blocks, numbering table), drafts convention-valid
  main and sub-issue bodies from the RFC house contract, and validates any
  issue body against that contract. Invoke whenever the user adds a
  sub-issue to an RFC, asks to update or refresh the RFC body, asks whether
  the RFC is in sync with its sub-issues, or asks to generate an RFC or
  sub-issue in the house format.
---

# RFC Sub-issue Sync

The RFC body is a manually curated append-only mirror of its native
sub-issues. A new sub-issue is tracked only when every mirror section knows
about it; the sub-issue's own body is not enough.

| Mirror section | Default heading | What changes per sub-issue |
| --- | --- | --- |
| Meta count line | `0. 元信息` | Sub-issue count and list |
| Capability map | `4.1 能力地图` | One table row |
| Tracking table | `6. 子 issue 跟踪` | One `[NNN]` row |
| Task list | `6.1 任务清单` | One tickable block |
| Numbering table | `13. 附录：编号对照` | One `[NNN]` ↔ issue row |

## Pipeline

```mermaid
flowchart TD
  S{RFC exists?} -- no --> M1[draft --kind main] --> M2[gh issue create] --> M3[check --kind main] --> A
  S -- yes --> A[audit: live sub-issues vs body mirrors]
  A --> B{drift present?}
  B -- none --> Z[in sync, exit 0]
  B -- sub-issue missing --> P[load references/rfc-convention.md]
  P --> C[draft --kind sub, next-free number]
  C --> D[gh issue create --parent N, verify sub_issues]
  D --> E[check the created sub-issue body]
  E -- fails --> C
  B -- rows stale or status mismatch --> R[render: patched body + sync plan]
  E -- passes --> R
  R --> G{placeholders, status mismatches and manual items reviewed?}
  G -- fix them --> R
  G -- yes --> H[gh issue edit with patched body]
  H --> I[re-audit with --body-file, expect exit 0]
  I --> Z
```

## Conventions (from RFC history)

The sub-issue contract in one line: a meta block on line one, a
number-free title, thirteen sections in the house order, the state
machine `规划 → 设计完成 → 待实施 → 已实现 → 已关闭`, and zero
placeholders from `设计完成` on. `check` also cross-checks the meta
RFC number and `[NNN]` against the RFC when they are supplied (live
`--all-subs` reads both from the RFC), and verifies section order. The
main RFC body is the header quote line plus §0–§13, with §11 embedding
the sub-issue contract. The full tables, the check-item mapping and the
draft structure live in `references/rfc-convention.md`; read it before
drafting, when a check report fails, or when hand-editing a body.

## Progressive Disclosure

Load on-demand content only when the current step needs it:

| Step | Load | Purpose |
| --- | --- | --- |
| `audit`, `render` | nothing beyond this file | the script enforces the mirror rules |
| `draft` (main or sub) | `references/rfc-convention.md` | the section order and meta-block format to fill |
| `check` (reading a failing report) | `references/rfc-convention.md` | map each failing check id to the house rule it encodes |
| hand-editing a body (state change, numbering fix) | `references/rfc-convention.md` | keep the append-only and meta-block-first discipline |
| adapting labels or the contract to another RFC layout | `scripts/rfc_subissue_sync.py` | the section-label flags and the contract lists |

## Script

All drift checks and edits go through the script, so rules are enforced
rather than remembered. Python 3.9+, standard library only. GitHub reads go
through the `gh` CLI.

```bash
S=skills/rfc-subissue-sync/scripts/rfc_subissue_sync.py

python3 $S audit --repo acme/console --issue 29 --pretty
python3 $S render --repo acme/console --issue 29 \
  --out patched-body.md --plan-out sync-plan.md --report-out report.json
python3 $S audit --repo acme/console --issue 29 --body-file patched-body.md
python3 $S draft --kind sub --rfc 29 --number 014 --title "简短功能名" --out sub.md
python3 $S draft --kind sub --repo acme/console --rfc 29 --title "简短功能名"  # resolves next free [NNN]
python3 $S check --kind sub --body-file sub.md --rfc 29 --number 014
python3 $S check --kind sub --body-file sub.md --state 设计完成  # completeness gate: fails on placeholders
python3 $S check --kind sub --repo acme/console --issue 29 --all-subs
python3 $S check --kind main --repo acme/console --issue 29
```

`audit` exits 0 when in sync, 1 on drift, 2 on error. Drift covers a
native sub-issue missing from the body or from any single mirror section,
unnumbered sub-issues, count-line mismatch or absence, a missing mirror
section, and mirror status cells that contradict the live open/closed
state. `render` writes the patched body, the markdown sync plan and the
JSON report locally; it fails fast when a required mirror section is
absent, and re-running on an already-rendered body is a no-op. `draft`
emits a convention-valid body skeleton (`--kind main|sub`; `sub` needs
`--rfc` and either `--number` or `--repo` to resolve the next free number
live; numbered title prefixes are rejected). `check` validates a body
against the contract, from a local file or a live issue (`--all-subs`
checks every native sub-issue of the RFC, comparing each meta block with
the RFC number and tracking `[NNN]`). None of the commands write to
GitHub.

Before running `draft`, or when a `check` report fails, read
`references/rfc-convention.md` for the full contract, the draft structure
and the check-item mapping.

Section labels are configurable for other RFC layouts: `--meta-label`,
`--count-line`, `--count-unit`, `--map-label`, `--track-label`,
`--tasks-label`, `--numbering-label`, `--updated-line`, `--progress-label`,
`--status-label`. Rehearse without network with `--body-file` plus
`--sub-issues-file` (no `--repo` needed).

## Rules

- **Numbers append, never reuse.** The next free `[NNN]` is `max(used)+1`,
  zero-padded to three digits, plus any numbers queued for currently
  unnumbered sub-issues. Gaps stay open; backfilling would break existing
  references. A shared number (two issues under one `[NNN]`) is flagged,
  never resolved by the script.
- **Append-only edits.** Existing rows are never rewritten. Only the count
  line and the last-updated date change in place; everything else is an
  append, and a date that is already current is left untouched.
- **The sub-issue list is the source of truth.** Every mirror section must
  reference every native sub-issue; drift is reported per section as well
  as body-wide. `body_only` issues that are not native sub-issues (derived
  or closed topics) are reported, not removed. Mirror status cells that
  contradict the live open/closed state are flagged with their exact row,
  but are never rewritten by the script.
- **No invented content.** Every issue number, title and link comes from
  `gh` output. New cells carry the placeholder `待补充` and the plan names
  each manual-review item.
- **The completeness gate is enforced by `check`, not remembered.** A body
  in `设计完成` or later state with `待补充` / `待拆解` left in it fails the
  check; `draft` output passes at `规划` by construction.
- **Timestamps are UTC+8**, `YYYY-MM-DD HH:mm:ss`.

## Workflow

1. **Audit first.** Run `audit` and report the drift: missing sub-issues
   (body-wide and per mirror section), unnumbered ones, the count
   mismatch, and stale status cells. An in-sync body exits 0.
2. **Draft and create** when a sub-issue is missing:
   `python3 $S draft --kind sub --repo acme/console --rfc 29 --title "简短功能名"`
   resolves the next free number live (or pass `--number 014` from `audit`),
   then `gh issue create --repo acme/console --parent 29 --title "简短功能名"
   --body-file sub.md`. Verify the native attachment:
   `gh api repos/acme/console/issues/29/sub_issues`. For a new RFC, draft
   with `--kind main`, create it, then fill `--rfc` with the real number.
3. **Check the created body:** `python3 $S check --kind sub --repo acme/console --issue 40`.
   Fix what fails; at `设计完成` or later, replace every placeholder before
   the state change.
4. **Render.** Run `render`. Read the plan: appended rows and blocks, the
   count fix, the date bump, and every manual-review item (progress line,
   status-mismatch rows, `待补充` cells). Fix the listed status cells in the
   patched body before applying.
5. **Apply after review:** `gh issue edit 29 --repo acme/console --body-file patched-body.md`.
6. **Re-audit** the new body with `--body-file` and expect exit 0. Verify
   the native list again with the `sub_issues` API.

## Non-goals

- It does not create issues on GitHub; that is one `gh issue create`, and
  routing a change into the right tracker is `change-intake`'s job.
- It does not apply edits to the remote body; the human reviews the plan
  and runs `gh issue edit`.
- It does not reword status prose or the progress line. It flags the exact
  mismatched status rows and the live open/closed counts for the human.
- It does not backfill old-generation sub-issues (pre-convention bodies)
  onto the new contract. `check` reports them; migration is a manual edit.
