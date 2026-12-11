# PR 合并（PR Merge）

使用 GitHub CLI（`gh`）把一个 GitHub Pull Request 走一遍受保护的合并流程：先判断是否真的应该合并，再以「无冲突」和「确认可合并」（CI 通过、分支是否落后）为硬门槛，完成合并，随后可选择关闭关联 issue、删除开发分支、推送发布 tag。每一步行为都是一个带安全默认值的可配置变量；任何一步检查有歧义时，技能会停下来询问，而不是猜。

## 安装

```bash
npx skills add https://github.com/chaos-design/skills --skill pr-merge
```

## 能力

| 步骤 | 检查什么 | 变量（默认值） |
| --- | --- | --- |
| 判断 | PR 处于 open、非 draft、确实需要合并 | `merge`（`judge`） |
| 冲突门槛 | `mergeable` 为 `MERGEABLE`，不是 `CONFLICTING` | `check_conflicts`（`true`） |
| 可合并门槛 | CI 检查通过、`mergeStateStatus` 为 clean/behind 已处理 | `verify_mergeable`（`true`） |
| 合并 | 以 merge commit 方式合并（`gh pr merge --merge`），绝不用 squash / rebase | 固定不变量 |
| 关闭 issue | 只有关闭类关键词引用、且处于 open 的 issue | `close_linked_issues`（`safe`） |
| 删除分支 | 合并成功后删除 head 分支 | `delete_dev_branch`（`true`） |
| 推送 tag | 确认是否需要推 tag，再推送 | `push_tag`（`true`） |

请求是自由文本：目标和覆盖项写在同一句话里，例如「合入 #42，保留分支，不推 tag」——技能先解析变量，向用户复述解析结果，再执行流程。

## 设计

- **任何一步都不靠猜。** 每个破坏性步骤都有自己的检查与默认值；检查有歧义时流程停下并询问。
- **冲突与 CI 是硬门槛。** `CONFLICTING` 或被阻塞的 PR 绝不合并；`BEHIND` 的 PR 先用普通 merge commit 把 head 同步到 base（绝不 rebase、绝不 force-push），再进入合并。
- **历史永远保留。** 合并方式固定为 merge commit：不使用 squash 或 rebase 合并，因此合入后每个原始 commit 都能在 base 分支上被找到。这是不变量，不是可配置变量。
- **只有关闭类关键词才关闭 issue。** 裸 `#N` 引用从不关闭；默认的 `safe` 模式下自动关闭 `Fixes`/`Closes`/`Resolves` 引用，拿不准的候选在 `ask` 模式下列出来让用户决定——技能从不凭印象关闭 issue。
- **分支只在 PR 合并后才删除。** 删除尚未合并 PR 的分支会被当作数据丢失而拒绝。
- **tag 是校验过的，不是拍脑袋。** 推送前会给出推导出的 tag 名与它指向的提交；与已有 tag 冲突时停下并询问。
- **先决策后执行。** 辅助脚本 `scripts/pr_merge_guard.py` 在任何 `gh` 命令执行前，基于 PR 状态快照与你的变量算出所有门槛决策，使方案固定、可审计；技能不会把 guard 的 `stop` / `ask` / `none` 结果二次猜测成破坏性操作。

## 用法

用自然语言请求触发，指明某个 PR（或省略以针对当前分支的 open PR），并附上任意变量覆盖：

```text
合入当前 PR                       # 判断 + 门槛 + 合并，随后按默认：安全关闭 issue、删分支、推 tag
合入 #42                        # 同上，针对明确编号
合入 #42，保留分支               # delete_dev_branch=false
合入 #42，不推 tag               # push_tag=false
合入 #42 并打 v2.0.0 tag         # 显式 tag_name
强制合入 #42，并确认要关闭哪些 issue   # merge=force，close_linked_issues=ask
```

## 默认行为

开箱即用时的行为：合并前判断、拒绝冲突与未通过的检查、以 **merge commit** 合并（保留完整 commit 记录）、只自动关闭显式关闭类引用的关联 issue、**删除开发分支**、**推送下一个 patch 版本 tag**。这些默认值都可以在请求里覆盖，唯独合并方式不可覆盖——保留 commit 历史是不变量，不是变量。

## 依赖

- `git`，以及已安装并认证的 `gh`（`command -v gh` 之后 `gh auth status`）——这是流水线的前置条件（§0）。只读门槛只需读权限；合并、删分支、推 tag 需要 token 具备 `repo` 权限与写权限。
- 被删除的 head 分支必须是你自己拥有或管理的。
- `scripts/pr_merge_guard.py` 仅依赖 Python 3.9+ 标准库。

## 测试

决策逻辑由一个确定性、无网络的门槛测试覆盖：

```bash
python3 -m py_compile skills/pr-merge/scripts/*.py
python3 tests/pr-merge/test_guard.py
```

`tests/pr-merge/state-*.json` 是 PR 状态夹具；`test_guard.py` 对每种情况（clean、conflicting、pending-check、foreign-branch、behind-base、draft、already-merged、opt-out）断言 guard 的精确决策。`.github/workflows/validate-skills.yml` 里的 CI `pr-merge` job 跑的是同样的两步。

## 非目标

- 不负责创建 PR、跑 CI、或亲自解冲突；这些是它检查的前置条件。
- 不移动或删除已有 tag、不改写历史、不触碰受保护/目标分支。
- 不关闭拿不准的 issue——这些会列出来交由用户决定。

## 许可证

Apache-2.0，见 [`LICENSE`](https://github.com/chaos-design/skills/blob/main/skills/pr-merge/LICENSE)。

