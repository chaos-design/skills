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

## Conventions (from RFC history)

The sub-issue contract of the new generation (owner decision, 2026-12-12):

- **Meta block first.** Line one of the body is
  `> RFC #N · 子议题 [NNN] · 状态：<状态机> · 依赖：<无 / #N>`; some
  issues wrap it in a `[!INFO]` callout with bold fields. Both forms are
  valid.
- **Titles carry no number.** `[NNN]` appears only in the meta block and
  the RFC tracking table, never as a `[NNN/设计]` title prefix.
- **Thirteen sections, in order**: `0. 元信息`, `1. 背景与问题陈述`,
  `2. 目标 / 非目标`, `3. 用户场景`, `4. 总体架构与数据模型`,
  `5. 接口 / 核心算法`, `6. 实现计划（WBS）与质量门禁`,
  `7. 测试策略（含负向用例）`, `8. 风险与缓解`, `9. 文档同步清单`,
  `10. 决策记录（含开放问题）`, `11. 任务清单（可勾选，与 RFC §6.1 对齐）`,
  `12. 验收标准（DoD）`.
- **State machine**: `规划 → 设计完成 → 待实施 → 已实现 → 已关闭`.
  State changes update the sub-issue meta block first, then the RFC §6 row.
  Comments never carry a third copy of the state.
- **Completeness gate**: at `设计完成` or later, the body carries zero
  `待补充` / `待拆解` placeholders.

The main RFC body is the header quote line plus sections §0–§13 listed in
the mirror table above; §11 embeds this convention so sub-issues have a
contract to conform to.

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
python3 $S check --kind sub --body-file sub.md            # gate: --state 设计完成 fails on placeholders
python3 $S check --kind sub --repo acme/console --issue 29 --all-subs
python3 $S check --kind main --repo acme/console --issue 29
```

`audit` exits 0 when in sync, 1 on drift, 2 on error. `render` writes the
patched body, the markdown sync plan and the JSON report locally. `draft`
emits a convention-valid body skeleton (`--kind main|sub`; `sub` requires
`--rfc` and `--number`, the next free one from `audit`). `check` validates
a body against the contract, from a local file or a live issue
(`--all-subs` checks every native sub-issue of the RFC). None of the
commands write to GitHub.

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
- **The completeness gate is enforced by `check`, not remembered.** A body
  in `设计完成` or later state with `待补充` / `待拆解` left in it fails the
  check; `draft` output passes at `规划` by construction.
- **Timestamps are UTC+8**, `YYYY-MM-DD HH:mm:ss`.

## Workflow

1. **Audit first.** Run `audit` and report the drift: missing sub-issues,
   unnumbered ones, the count mismatch. An in-sync body exits 0.
2. **Draft and create** when a sub-issue is missing:
   `python3 $S draft --kind sub --rfc 29 --number 014 --title "简短功能名"`,
   then `gh issue create --repo acme/console --parent 29 --title "简短功能名"
   --body-file sub.md`. Verify the native attachment:
   `gh api repos/acme/console/issues/29/sub_issues`. For a new RFC, draft
   with `--kind main`, create it, then fill `--rfc` with the real number.
3. **Check the created body:** `python3 $S check --kind sub --repo acme/console --issue 40`.
   Fix what fails; at `设计完成` or later, replace every placeholder before
   the state change.
4. **Render.** Run `render`. Read the plan: appended rows and blocks, the
   count fix, the date bump, and every manual-review item (progress line,
   status markers, `待补充` cells).
5. **Apply after review:** `gh issue edit 29 --repo acme/console --body-file patched-body.md`.
6. **Re-audit** the new body with `--body-file` and expect exit 0. Verify
   the native list again with the `sub_issues` API.

## Non-goals

- It does not create issues on GitHub; that is one `gh issue create`, and
  routing a change into the right tracker is `change-intake`'s job.
- It does not apply edits to the remote body; the human reviews the plan
  and runs `gh issue edit`.
- It does not reword status prose or the progress line. It flags them.
- It does not backfill old-generation sub-issues (pre-convention bodies)
  onto the new contract. `check` reports them; migration is a manual edit.
