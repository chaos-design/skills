---
name: rfc-subissue-sync
description: >
  Keeps an RFC umbrella issue's body in sync with its native GitHub
  sub-issues. Audits drift between the live sub-issue list and the body's
  append-only mirror sections (meta count line, capability map, tracking
  table, tickable task blocks, numbering table), assigns the next free [NNN]
  number, and renders a patched body plus a review plan locally. Invoke
  whenever the user adds a sub-issue to an RFC, asks to update or refresh the
  RFC body, or asks whether the RFC is in sync with its sub-issues.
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
```

`audit` exits 0 when in sync, 1 on drift, 2 on error. `render` writes the
patched body, the markdown sync plan and the JSON report locally. It never
writes to GitHub.

Section labels are configurable for other RFC layouts: `--meta-label`,
`--count-line`, `--count-unit`, `--map-label`, `--track-label`,
`--tasks-label`, `--numbering-label`, `--updated-line`, `--progress-label`.
Rehearse without network with `--body-file` plus `--sub-issues-file`.

## Rules

- **Numbers append, never reuse.** The next free `[NNN]` is `max(used)+1`,
  zero-padded to three digits. Gaps stay open; backfilling would break
  existing references. A shared number (two issues under one `[NNN]`) is
  flagged, never resolved by the script.
- **Append-only edits.** Existing rows are never rewritten. Only the count
  line and the last-updated date change in place; everything else is an
  append.
- **The sub-issue list is the source of truth.** `body_only` issues that are
  not native sub-issues (derived or closed topics) are reported, not
  removed.
- **No invented content.** Every issue number, title and link comes from
  `gh` output. New cells carry the placeholder `待补充` and the plan names
  each manual-review item.
- **Timestamps are UTC+8**, `YYYY-MM-DD HH:mm:ss`.

## Workflow

1. **Audit first.** Run `audit` and report the drift: missing sub-issues,
   unnumbered ones, the count mismatch. An in-sync body exits 0.
2. **Create the sub-issue** when one is missing:
   `gh issue create --repo acme/console --parent 29 --title "[011/设计] 简短功能名"`.
   Verify the native attachment:
   `gh api repos/acme/console/issues/29/sub_issues`.
3. **Render.** Run `render`. Read the plan: appended rows and blocks, the
   count fix, the date bump, and every manual-review item (progress line,
   status markers, `待补充` cells).
4. **Apply after review:** `gh issue edit 29 --repo acme/console --body-file patched-body.md`.
5. **Re-audit** the new body with `--body-file` and expect exit 0. Verify
   the native list again with the `sub_issues` API.

## Non-goals

- It does not create sub-issues; that is `change-intake` or one
  `gh issue create` command.
- It does not apply edits to the remote body; the human reviews the plan
  and runs `gh issue edit`.
- It does not reword status prose or the progress line. It flags them.
