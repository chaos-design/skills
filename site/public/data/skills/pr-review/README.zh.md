# PR Review（代码评审）

评审一个 GitHub Pull Request，输出按严重程度分级、可直接执行的结论。Bug 优先，其次才是结构、性能与行为变化。同一套流程也覆盖未提交的工作区改动、单次提交与分支差异。针对 PR 时，评审默认以**闭环**运行：评审结论以评论发到 PR，随后在 head 分支修复 P0/P1 问题、验证、推送，并补一条简短的跟进评论列出已修项。各阶段是**默认开启、显式关闭（opt-out）**——请求里带 "只评审" / "不评论" / "不修复" 时关闭对应阶段；明确写出的参数永远优先于默认值。

## 安装

```bash
npx skills add https://github.com/chaos-design/skills --skill pr-review
```

## 能力

| 输入 | 触发 | 结果 |
| --- | --- | --- |
| PR 链接 / 编号 | "review `https://github.com/org/repo/pull/9`" | **默认闭环**：`gh pr` 获取上下文与 diff，评论发出评审，再在 head 分支修复 P0/P1、验证、推送，以跟进评论闭环 |
| PR 链接 / 编号 | "review `.../pull/9`，不评论" / "不修复" | 单行参数即可关闭某一阶段：只修不评 / 只评不修 |
| PR 链接 / 编号 | "review `.../pull/9`，只评审" | 只出报告，不发评论，不动代码 |
| 无参数（默认） | "review 未提交的改动" | 评审 `git diff`、`git diff --cached` 与未跟踪的新文件；没有 PR 可评论，修复就地完成、不推送 |
| 提交哈希 | "review 4d97295" | `git show <hash>` |
| 分支 | "review main...HEAD" / "对照 main 评审当前分支" | `git diff <branch>...HEAD` |

请求是自由文本：目标可能和附加指令写在同一句话里，技能会先解析出目标和标志位，再开始执行。没写任何附加指令 = 完整默认管线；写出的参数永远优先。

## 设计

- **只看 diff 不够**。每个被修改的文件都会完整读一遍——孤立看有问题的代码，放在上下文里可能是对的，反之亦然。PR 场景会读 PR 描述里的意图；意图与 diff 不一致本身就是一条发现。
- **不确定就不说**。每条发现都经过调查才报告；不虚构假设性问题；无法验证时会明确说 "不确定 X"，而不是当作确定问题提出。
- **给场景，不给感觉**。每条发现都会写清触发它所需的确切输入、环境或场景，严重程度取决于这些条件。
- **只发普通评论，不做裁决**。PR 评审以一条普通评论发出（`gh pr comment --body-file`），不会提交 approve / request-changes 评审，合并决定留给维护者。
- **默认开启，显式关闭**。针对 PR 时，评论与修复阶段默认运行；请求里明确写出不需要才关闭对应阶段，"只评审" 两个阶段都关；写出的参数永远优先于默认。
- **闭环，且范围限于本次评审**。修复阶段只处理本次评审指出的 P0/P1 发现，P2 仅在点名时处理；不碰 diff 之外的既有代码；若某条修复需要超出 PR 范围的设计变更，停下询问，不擅自扩大。每条修复提交前必须验证，跟进评论只声明实际已推送的内容。

## 用法

直接用自然语言触发，四种模式任选：

```text
review https://github.com/org/repo/pull/9            # 默认：评论 + 修复 P0/P1 闭环
review https://github.com/org/repo/pull/9，不评论      # 只修复，不发 PR 评论
review https://github.com/org/repo/pull/9，不修复      # 只评论，不改代码
review https://github.com/org/repo/pull/9，只评审      # 只出报告，报告留在对话里
review https://github.com/org/repo/pull/9，把P2也修了  # 默认闭环外加 P2 修复
review                              # 评审未提交的改动（默认）
review 4d97295                      # 评审指定提交
review main...HEAD                  # 评审相对 main 的分支差异
```

发现按严重程度排序：

| 标签 | 含义 |
| --- | --- |
| **P0** | 阻断性 bug；在真实场景中必然出问题 |
| **P1** | 疑似 bug 或有风险的行为变化；需要修复或确认 |
| **P2** | 轻微问题：结构、命名、可维护性 |

每条发现引用 `path:line`，说明哪里会坏、需要什么场景、建议怎么改。报告以一行结论收尾：各严重程度的数量，以及是否可以直接合并。

## 示例（One-shot）

```text
review https://github.com/org/repo/pull/42
```

报告形态（示意）：

> **P1** `src/lib/upstream.ts:31` — 创建了 5 秒的 `AbortSignal.timeout`，但没有传给
> `fetch`：上游停滞时不会按 5 秒快速失败，而是挂到平台默认超时。任何经过卡死代理的
> 请求都会触发。修复：`fetch(url, { signal })`。
>
> **P2** `src/lib/upstream.ts:12` — `MAX_RETRIES` 只在本模块内引用，导出是多余的，
> 建议移除。
>
> 结论：0 P0 · 1 P1 · 1 P2 — 修复 P1 后即可合并。

## 依赖

- diff 模式需要 `git`；PR 模式需要已认证的 `gh`（`gh auth status`）。
- 对被评审仓库有读权限；PR 全文件上下文需要 `gh pr checkout`。修复阶段还要求对 PR 的 head 分支有写权限（自己的 fork 或所在仓库）——没有则报告 blocked，不推送。

## 非目标

- 默认不修复 diff 之外的代码：修复阶段（PR 目标默认开启，可显式关闭）只处理本次评审指出的 P0/P1，点名才修 P2，到此为止。
- 不 approve、也不阻塞 PR；评论只是建议。
- 不评审 diff 之外的既有代码。

## 许可证

Apache-2.0，见 [`LICENSE`](https://github.com/chaos-design/skills/blob/main/skills/pr-review/LICENSE)。

