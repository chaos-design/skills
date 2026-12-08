# PR Create（快速创建 PR）

在一个可配置的基分支上，用 GitHub CLI（`gh`）快速开一个 GitHub Pull Request，
并让结果处于"可以之后补功能"的安全状态。**基分支是一个变量**：调用时传入，
默认 `main`，也可是 `develop` 或任意分支。产出的是一个规范、干净的 PR——
Conventional-Commit 风格的标题，外加固定的正文模板（Summary / Changes /
Testing）和一份 **Follow-ups 清单**，把"还没做完的功能"记在那里。等真正的
功能实现后，技能**往同一个 PR 追加**，而不是再开一个新 PR。

## 安装

```bash
npx skills add https://github.com/chaos-design/skills --skill pr-create
```

## 能力

| 步骤 | 做什么 | 变量（默认值） |
| --- | --- | --- |
| 解析基分支 | 采用指定 base，默认 `main` | `base`（`main`） |
| 守卫 head | head 不能等于 base，且须领先 base | `head`（当前分支） |
| 规范标题 | Conventional-Commit 风格，单行，≤72 字符，不臆造 | `title`（推导） |
| 规范正文 | Summary / Changes / Testing + Follow-ups 清单 | `body`（模板） |
| 创建 | `gh pr create --base <b> --head <h>`（+ draft/labels/reviewers） | `draft` / `labels` / `reviewers` |
| 补充 | 把真正功能追加到**同一个** PR，勾选 Follow-ups | `mode`（`create`）、`pr_number` |

请求是自由文本：基分支与覆盖项写在同一句话里，例如"在 `develop` 上开个 PR，
文档我待会再补"——技能先解析变量、把解析结果报给用户，再跑流程。

## 设计

- **基分支是输入，不是假设。** 默认 `main`；显式指定则以其为准。base 不存在
  时停下追问，绝不猜。
- **不开空转 PR。** head == base，或 head 未领先 base，都直接停止。
- **诚实的占位。** 正文空章节渲染 `_待补充_`，绝不编造内容；Follow-ups 记录
  的是用户真实的"还没做"。这正是"功能稍后再补"安全的原因。
- **补充而非重复。** 真正功能追加到已有 PR（勾选 Follow-ups）。若补充的是
  一大块新功能，也可能该单独开 PR——技能会明说，而不是悄悄塞进去。
- **先决策后执行。** `scripts/pr_create_guard.py` 在跑 `gh` 前就从 JSON 快照
  算出闸门决策与精确的 `gh` 命令，让计划确定且可审计。

## 用法

用自然语言触发，指定 base（省略则 `main`），可加覆盖项：

```text
open a PR for this branch                        # base=main, head=当前分支
open a PR against develop                         # base=develop
open a PR against develop, draft, label skill     # draft=true, labels=skill
快速基于 main 开一个 PR，稍后补功能              # base=main, 稍后填 followups
supplement the feature on #57                     # mode=supplement, pr_number=57
```

## PR 规范（正文契约）

每个 PR 正文都遵循同一套模板，保证评审体验一致：

```markdown
## Summary
<一句话到两句话：做了什么、为什么>

## Changes
- <每条改动一个要点>

## Testing
- <命令 / 手动步骤，或"暂无测试——见 Follow-ups">

## Follow-ups
- [ ] <尚未完成的功能>
```

空章节渲染占位；Follow-ups 是 `supplement` 模式要逐项勾选的扩展点。

## 默认行为

开箱即用：目标为 `main`（或指定 base），用当前分支做 head，开一个**可合并**
（非 draft）的 PR，标题自动推导，未完成事项记为 Follow-ups 清单。这些都可
在请求中覆盖。

## 依赖

- `git`，以及已认证的 `gh`（`gh auth status`），创建 PR 需要 `repo` scope。
- `scripts/pr_create_guard.py` 仅需 Python 3.9+ 标准库。

## 测试

决策逻辑由一个确定性、无网络的闸门测试覆盖：

```bash
python3 -m py_compile skills/pr-create/scripts/*.py
python3 tests/pr-create/test_guard.py
```

`tests/pr-create/state-*.json` 是分支/PR 状态夹具；`test_guard.py` 对每个夹具
断言 guard 的精确决策（正常、同分支、未领先、无 gh、补充、自定义 base）。
`.github/workflows/validate-skills.yml` 里的 CI `pr-create` job 跑同样的两步。

## 非目标

- 不实现功能、不跑 CI、不解决冲突——这些是它要检查的前置条件。
- 不合并 PR——那是 `pr-merge` 技能的职责。
- 该补充时不开第二个 PR。

## 许可证

Apache-2.0，见 [`LICENSE`](https://github.com/chaos-design/skills/blob/main/skills/pr-create/LICENSE)。

