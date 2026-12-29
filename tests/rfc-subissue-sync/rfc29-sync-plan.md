# RFC #29 sync plan (chaos-design/astro)

Generated 2026-12-29 17:04:08 (UTC+8).

Drift summary:
- Native sub-issues: 10; in body: 10; count line declares 10; expected 13.
- Missing from body sections: [40, 42, 43].
- Unnumbered sub-issues: [40, 42, 43] (next free number: [011]).
- Body-only issues (derived or closed, informational): [33, 34, 35].
- Shared numbers (informational): {"007": [33, 36]}.

Planned edits:
- **能力地图** — append table row for #40 ([011]):
  `| 待补充 | 原子化映射规则页面：Hook → Atom 规则可视化与本地 / 远程可加载自定义 | [#40](https://github.com/chaos-design/astro/issues/40) | ⚪ 规划中 | 待补充 |`
- **能力地图** — append table row for #42 ([012]):
  `| 待补充 | 子 Agent 会话监控：主 Agent 派生的子 Agent 捕获与呈现 | [#42](https://github.com/chaos-design/astro/issues/42) | ⚪ 规划中 | 待补充 |`
- **能力地图** — append table row for #43 ([013]):
  `| 待补充 | 完整 Prompt 捕获与呈现：每轮大模型实际读取的完整输入 | [#43](https://github.com/chaos-design/astro/issues/43) | ⚪ 规划中 | 待补充 |`
- **子 issue 跟踪** — append table row for #40 ([011]):
  `| [011] | [#40](https://github.com/chaos-design/astro/issues/40) 原子化映射规则页面：Hook → Atom 规则可视化与本地 / 远程可加载自定义 | ⚪ 规划中 | 待补充 | [清单](#61-任务清单可勾选) |`
- **子 issue 跟踪** — append table row for #42 ([012]):
  `| [012] | [#42](https://github.com/chaos-design/astro/issues/42) 子 Agent 会话监控：主 Agent 派生的子 Agent 捕获与呈现 | ⚪ 规划中 | 待补充 | [清单](#61-任务清单可勾选) |`
- **子 issue 跟踪** — append table row for #43 ([013]):
  `| [013] | [#43](https://github.com/chaos-design/astro/issues/43) 完整 Prompt 捕获与呈现：每轮大模型实际读取的完整输入 | ⚪ 规划中 | 待补充 | [清单](#61-任务清单可勾选) |`
- **编号对照** — append table row for #40 ([011]):
  `| [011] | [#40](https://github.com/chaos-design/astro/issues/40) | 原子化映射规则页面：Hook → Atom 规则可视化与本地 / 远程可加载自定义 |`
- **编号对照** — append table row for #42 ([012]):
  `| [012] | [#42](https://github.com/chaos-design/astro/issues/42) | 子 Agent 会话监控：主 Agent 派生的子 Agent 捕获与呈现 |`
- **编号对照** — append table row for #43 ([013]):
  `| [013] | [#43](https://github.com/chaos-design/astro/issues/43) | 完整 Prompt 捕获与呈现：每轮大模型实际读取的完整输入 |`
- **任务清单** — append task block for #40 ([011]):
  **[#40] 原子化映射规则页面：Hook → Atom 规则可视化与本地 / 远程可加载自定义**
  - [ ] 待补充
  - [ ] DoD 验收
- **任务清单** — append task block for #42 ([012]):
  **[#42] 子 Agent 会话监控：主 Agent 派生的子 Agent 捕获与呈现**
  - [ ] 待补充
  - [ ] DoD 验收
- **任务清单** — append task block for #43 ([013]):
  **[#43] 完整 Prompt 捕获与呈现：每轮大模型实际读取的完整输入**
  - [ ] 待补充
  - [ ] DoD 验收
- **元信息** — raise the sub-issue count on the count line:
  `| 子议题 | 13 项：原生 Sub-issues 6 项（[#26](https://github.com/chaos-design/astro/issues/26) / [#27](https://github.com/chaos-design/astro/issues/27) / [#28](https://github.com/chaos-design/astro/issues/28) / [#31](https://github.com/chaos-design/astro/issues/31) / [#32](https://github.com/chaos-design/astro/issues/32) / [#36](https://github.com/chaos-design/astro/issues/36)）+ PR #30 同期派生议题 3 项（[#33](https://github.com/chaos-design/astro/issues/33) / [#34](https://github.com/chaos-design/astro/issues/34) / [#35](https://github.com/chaos-design/astro/issues/35)，均已关闭）+ 规划议题 1 项（[#37](https://github.com/chaos-design/astro/issues/37)，`[010]`） |`
- **last-updated line** — refresh the date to 2026-12-29:
  `> RFC · 原生 issue [#29](https://github.com/chaos-design/astro/issues/29) · 状态：**Open for comments** · 最后更新：2026-12-29`

Manual review before applying:
- The progress line in the task-list section is not auto-updated; reword the closed/open counts.
- Status and prerequisite cells carry placeholder values; fill them from the sub-issue meta block.
- Status markers in the body may lag sub-issue state; refresh rows whose issue closed or changed state.

Apply after review:

```bash
gh issue edit 29 --repo chaos-design/astro --body-file <patched-body-file>
```
