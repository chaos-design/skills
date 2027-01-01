# RFC house contract (loaded on demand)

Read this file before running `draft`, when reading a failing `check`
report, or when hand-editing a main or sub-issue body. Plain `audit` and
`render` runs do not need it; the script enforces the mirror rules itself.
The `draft` output of `scripts/rfc_subissue_sync.py` is the canonical
template: re-run the script instead of copying a static copy of the
skeletons below.

## Sub-issue contract

The convention of the new-generation sub-issues (owner decision,
2026-12-12). Old-generation bodies predate it and report as
non-conforming; backfilling them is a manual edit, never automated.

| Item | Rule |
| --- | --- |
| Meta block | Line one of the body: `> RFC #N · 子议题 [NNN] · 状态：<状态机> · 依赖：<无 / #N>`. A `[!INFO]` callout with bold fields is also valid. |
| Number | `[NNN]` is `max(used)+1`, zero-padded to three digits. Append-only: gaps stay open, numbers are never reused, a shared number is flagged by `audit`, not resolved. |
| Title | Short capability name only, no `[NNN/设计]` prefix. The number lives in the meta block and the RFC tracking table, not the title. |
| Sections | Thirteen, in this order: `0. 元信息`, `1. 背景与问题陈述`, `2. 目标 / 非目标`, `3. 用户场景`, `4. 总体架构与数据模型`, `5. 接口 / 核心算法`, `6. 实现计划（WBS）与质量门禁`, `7. 测试策略（含负向用例）`, `8. 风险与缓解`, `9. 文档同步清单`, `10. 决策记录（含开放问题）`, `11. 任务清单（可勾选，与 RFC §6.1 对齐）`, `12. 验收标准（DoD）`. |
| State machine | `规划 → 设计完成 → 待实施 → 已实现 → 已关闭`. A state change updates the sub-issue meta block first, then the RFC §6 tracking row. Comments never carry a third copy of the state. |
| Completeness gate | At `设计完成` or later the body carries zero `待补充` / `待拆解` placeholders. `check` enforces it; `draft` output passes at `规划` by construction. |
| Placeholders | Honest only: `待补充` for missing content, `待拆解` for unbuilt task lists. Never invented content. |

## Main RFC structure

Header quote line (`> RFC · 原生 issue #N · 状态 · 最后更新`), then §0–§13:

| Section | Content |
| --- | --- |
| `0. 元信息` | Count line (`子议题 N 项` + full list) and completion condition |
| `1. 摘要` / `2. 动机` | One-paragraph summary; the gaps this RFC closes |
| `3. 目标 / 非目标` | G1…Gn / N1…Nn |
| `4. 完整功能全景` | `4.1` capability map table (层 / 能力 / 子议题 / 状态 / 前置) + status legend; `4.2` architecture overview |
| `5. 设计原则与硬约束` | Numbered invariants |
| `6. 子 issue 跟踪` | Mirror table (`[NNN]` / issue link / status / prerequisite / task link) |
| `6.1 任务清单` | One tickable block per sub-issue + the progress line |
| `7. 依赖与推进顺序` | Milestones and their prerequisites |
| `8. 跨 issue 决策记录` | D1…Dn with rationale |
| `9. 风险与开放问题` | Risk / owner / mitigation |
| `10. 验收标准` | RFC definition of done |
| `11. 子 issue 规范化约定` | Embeds the sub-issue contract above, so sub-issues have a contract to conform to |
| `12. 文档与 catalog 同步清单` | Docs that must move with each change |
| `13. 附录：编号对照` | The `[NNN]` ↔ issue numbering table, the numbering authority |

## Check items

`check` reports one entry per item. The `label:*` ids carry the
contract's section key.

| id | validates |
| --- | --- |
| `meta-block` | a parseable `RFC #N · 子议题 [NNN] · 状态 · 依赖` block in the first five lines |
| `rfc-match` | the meta block's `RFC #N` equals the expected RFC (`--rfc`, or the umbrella in `--all-subs`) |
| `number-match` | the `[NNN]` in the meta block equals the expected number (`--number`, or the RFC tracking table in `--all-subs`) |
| `state-valid` | the parsed state (or `--state` override) is a state-machine value |
| `label:meta-section` … `label:dod` | one per sub-issue section, matched as heading substrings: 元信息 / 背景 / 目标 / 非目标 / 场景 / 架构 / 接口 or 算法 / 实现计划 or WBS / 测试 / 风险 / 文档同步 / 决策 / 任务清单 / DoD or 验收 |
| `section-order` | the present contract sections appear in the house order |
| `task-checkbox` | at least one `- [ ]` / `- [x]` line under 任务清单 |
| `completeness-gate` | no `待补充` / `待拆解` while the state is `设计完成` or later (or the `--state` override) |
| `title-convention` | the issue title carries no `[NNN]` / `[NNN/…]` / `[NNN・…]` prefix |
| `section-order` (main) | §0–§13 and the embedded contract appear in the house order |
| `count-line` (main) | the 元信息 section declares a `N 项` count |
| `last-updated` (main) | the header line carries a `YYYY-MM-DD` date |
| `state-machine` (main) | the convention section defines the machine |
| `numbering-rows` (main) | every `[NNN]` table row references an issue |

## Mirror drift checks (`audit` / `render`)

| condition | reported as |
| --- | --- |
| Native sub-issue absent from the body-wide issue references | `drift.missing_from_body` |
| Native sub-issue absent from one mirror section (capability map / tracking table / numbering table / task list) | `drift.missing_from_sections.<section>` |
| No `[NNN]` row or old `[NNN/…]` title prefix for a native sub-issue | `drift.unnumbered` (assigned next free numbers in `render`) |
| Count line missing or not equal to the expected number of tracked issues | `drift.count_line_missing` / `counts.mismatch` |
| Required mirror section heading not found | `drift.sections_not_found` (`render` stops) |
| Live sub-issue `closed` but mirror status cell has no closed marker, or the reverse | `drift.status_mismatches` (row-level manual fix) |
