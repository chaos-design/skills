# RFC Sub-issue Sync

Keeps the body of an RFC umbrella issue in sync with its native GitHub
sub-issues. The body is a manually curated, append-only mirror: a meta count
line, a capability map, a tracking table, tickable task blocks and a
numbering table. Adding one sub-issue updates every mirror section in one
pass, because the sub-issue's own body is not enough. This skill audits the
drift, renders the missing rows and blocks locally, drafts main and
sub-issue bodies from the house convention contract, and validates any
body against it. The `gh issue edit` stays with a reviewed human.

## Install

```bash
npx skills add https://github.com/chaos-design/skills --skill rfc-subissue-sync
```

## What it does

| Stage | Trigger | Result |
| --- | --- | --- |
| Audit | Sub-issues were added or closed, or you ask "is the RFC in sync?" | A JSON drift report: missing sub-issues, unnumbered sub-issues, count-line mismatch, shared `[NNN]` numbers. Exit 1 on drift. |
| Draft | A main or sub-issue needs a body | A convention-valid skeleton: meta block, the thirteen sub-issue sections in order, the §0–§13 main structure, all placeholders honest. |
| Check | A body was drafted, created, or edited | A contract report: meta block, section labels, state machine value, tickable task list, title convention, completeness gate. Exit 1 on failure. |
| Render | Drift is confirmed | A patched body file and a markdown sync plan: the rows and blocks to append, the count fix, the date bump, and every manual-review item. |
| Apply | The plan is reviewed | One `gh issue edit` with the patched body. A re-audit of the new body exits 0. |

## Design

- **The sub-issue list is the source of truth.** The body is a mirror of the
  native sub-issue list. Drift is any native sub-issue that no mirror
  section references, plus a count line that does not add up.
- **Numbers append, never reuse.** The next free `[NNN]` is always
  `max(used)+1`. Gaps stay open because backfilling would break existing
  references; a shared number is flagged, not resolved.
- **Append-only edits.** Existing rows are never rewritten. Only the count
  line and the last-updated date change in place; everything else is an
  append, so a re-run is idempotent.
- **Local render, human apply.** The script never writes to GitHub. The
  patched body and the plan are local files; applying is a reviewed
  `gh issue edit`.
- **Honest placeholders.** Cells that carry no real value get `待补充`, and
  the plan names each item that needs a human (progress line, status
  markers, prerequisites).
- **The convention is a gate, not a memo.** `draft` emits a body that
  passes `check` at `规划` by construction; at `设计完成` or later, any
  leftover `待补充` / `待拆解` fails the check. State machine:
  `规划 → 设计完成 → 待实施 → 已实现 → 已关闭`.
- **The contract comes from house history.** The meta block, the thirteen
  sub-issue sections, number-free titles and the append-only numbering are
  the convention the new-generation sub-issues follow; old-generation
  bodies report as non-conforming, and that is information, not a bug.
- **On-demand content is explicit.** The full contract, the draft
  structure and the check-item mapping live in
  `references/rfc-convention.md` and load only at the draft/check step or
  during a hand edit. A plain `audit` / `render` run stays self-contained.
  The whole flow is one pipeline diagram in `SKILL.md`.

## Usage

```bash
S=skills/rfc-subissue-sync/scripts/rfc_subissue_sync.py

python3 $S audit --repo acme/console --issue 29 --pretty
python3 $S render --repo acme/console --issue 29 \
  --out patched-body.md --plan-out sync-plan.md --report-out report.json
python3 $S audit --repo acme/console --issue 29 --body-file patched-body.md
python3 $S draft --kind sub --rfc 29 --number 014 --title "简短功能名" --out sub.md
python3 $S check --kind sub --body-file sub.md
python3 $S check --kind sub --repo acme/console --issue 29 --all-subs
```

| Command | Purpose |
| --- | --- |
| `audit --repo R --issue N` | JSON drift report to stdout or `--report-out`; exit 0 in sync, 1 on drift, 2 on error |
| `render --repo R --issue N` | Patched body (`--out`), markdown plan (`--plan-out`), report (`--report-out`); `--status-cell` sets the default status for new rows |
| `draft --kind main\|sub` | Convention-valid body skeleton; `sub` needs `--rfc` and `--number` (the next free one from `audit`), plus `--title`, `--dep`, `--status` |
| `check --kind main\|sub` | Contract report from `--body-file` or a live `--repo`/`--issue`; `--all-subs` checks every native sub-issue of the RFC; `--state` overrides the parsed state for the completeness gate |

Section labels are configurable: `--meta-label`, `--count-line`,
`--count-unit`, `--map-label`, `--track-label`, `--tasks-label`,
`--numbering-label`, `--updated-line`, `--progress-label`. The defaults
target the Chinese RFC layout (元信息 / 能力地图 / 子 issue 跟踪 / 任务清单
/ 编号对照). `--body-file` and `--sub-issues-file` rehearse offline from
local files.

## Requirements

- Python 3.9+, standard library only.
- The `gh` CLI, authenticated with read access to the target repository.
- GitHub sub-issues enabled on the repository (the REST `sub_issues`
  endpoint).

## Non-goals

- It does not create sub-issues. Use `change-intake` or `gh issue create
  --parent N`.
- It does not apply edits to the remote body; the human runs `gh issue
  edit` after reviewing the plan.
- It does not reword status prose or the progress line. It flags them for
  review.
- It does not backfill old-generation sub-issues onto the new contract.
  `check` reports them; migration is a manual edit.

## License

Apache-2.0. See [`LICENSE`](https://github.com/chaos-design/skills/blob/main/skills/rfc-subissue-sync/LICENSE).

