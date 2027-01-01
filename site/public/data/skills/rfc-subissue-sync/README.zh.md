# RFC 子 Issue 同步

让 RFC 主 issue 的正文与其原生 GitHub 子 issue 保持同步。正文是人工维护的
append-only 镜像：元信息计数行、能力地图、跟踪表、可勾选任务块与编号对照表。
新增一个子 issue 需要一次更新全部镜像小节，因为子 issue 自身的正文不够。
本 Skill 审计漂移、在本地渲染缺失的行与任务块、按团队规范模板生成主 issue
与子 issue 正文、并对任意正文做契约校验。`gh issue edit` 留给
人工审阅后执行。

## 安装

```bash
npx skills add https://github.com/chaos-design/skills --skill rfc-subissue-sync
```

## 功能

| 阶段 | 触发 | 结果 |
| --- | --- | --- |
| 审计 | 新增或关闭了子 issue，或你问「RFC 同步了吗」 | JSON 漂移报告：缺失的子 issue（正文全局与各镜像小节）、未编号的子 issue、计数行不一致或缺失、`[NNN]` 双占、与子 issue 实时开闭状态矛盾的镜像状态单元格。有漂移时退出码 1。 |
| 生成 | 需要一份主 issue 或子 issue 正文 | 符合团队规范的骨架：元信息块、十三个子 issue 小节按序排列、§0–§13 主结构，占位符全部诚实。`--repo` 可实时解析下一个空闲 `[NNN]`。 |
| 校验 | 正文已生成、已创建或已编辑 | 契约报告：元信息块、RFC 编号与 `[NNN]` 交叉校验、小节顺序、小节标签、状态机取值、可勾选任务、标题规范、完整性门禁。`--all-subs` 按 RFC 逐个校验原生子 issue。不通过时退出码 1。 |
| 渲染 | 确认了漂移 | 打补丁的正文文件与 Markdown 同步计划：按 `[NNN]` 升序追加的行和任务块、计数修正、更新日期、所有需人工确认的项（含精确到行的状态不一致）。 |
| 应用 | 计划审阅通过 | 一条 `gh issue edit` 应用补丁正文。对新正文复审计，退出码 0。 |

## 设计

- **子 issue 列表是真相源。** 正文是原生 sub-issue 列表的镜像。漂移即
  「原生子 issue 在正文全局或任一镜像小节缺失」加上「计数行对不上 / 缺失」、
  「镜像小节缺失」、「镜像状态单元格与实时开闭状态矛盾」。
- **编号只追加、不复用。** 下一个空闲 `[NNN]` 为 `max(已用)+1`，再加当前
  未编号子 issue 排队占用的编号。空号不回填，回填会破坏既有引用；
  双占编号只标记、不代决。
- **append-only 编辑。** 既有行永不重写。只有计数行与最后更新日期原地变更，
  其余皆为追加，重复运行幂等（日期已是当天则不动）；缺少必要镜像小节时
  `render` 直接报错退出。
- **本地渲染、人工应用。** 脚本从不写 GitHub。补丁正文与计划都是本地文件，
  应用是人工审阅后的 `gh issue edit`。
- **占位符诚实。** 没有真实取值的单元格一律写 `待补充`，计划逐一点名需要
  人工处理的项（进度行、状态标记、前置依赖）。
- **规范是门禁，不是备注。** `draft` 生成的正文在 `规划` 状态下构造即通过
  `check`，并拒绝带序号的标题前缀；进入 `设计完成` 或之后，残留
  `待补充` / `待拆解` 即判不通过。`check` 同时校验小节顺序，并在给定预期时
  交叉校验元信息块里的 RFC 编号与 `[NNN]`（`--all-subs` 自动从 RFC 镜像读取）。
  状态机：`规划 → 设计完成 → 待实施 → 已实现 → 已关闭`。
- **契约来自团队历史。** 元信息块、十三个子 issue 小节、标题不带序号、
  编号只追加，是新代子 issue 的既有规范；旧代正文报「不符合」是信息，
  不是缺陷，回填由人工决定。
- **按需加载的内容是明确的。** 完整契约、骨架结构与 check 项对照放在
  `references/rfc-convention.md`，只在 draft/check 或人工改正文时加载；
  纯 audit/render 不需要读它。完整流程是 SKILL.md 里一张 Pipeline 流程图。

## 用法

```bash
S=skills/rfc-subissue-sync/scripts/rfc_subissue_sync.py

python3 $S audit --repo acme/console --issue 29 --pretty
python3 $S render --repo acme/console --issue 29 \
  --out patched-body.md --plan-out sync-plan.md --report-out report.json
python3 $S audit --repo acme/console --issue 29 --body-file patched-body.md
python3 $S draft --kind sub --rfc 29 --number 014 --title "简短功能名" --out sub.md
python3 $S draft --kind sub --repo acme/console --rfc 29 --title "简短功能名"
python3 $S check --kind sub --body-file sub.md --rfc 29 --number 014
python3 $S check --kind sub --repo acme/console --issue 29 --all-subs
```

| 命令 | 用途 |
| --- | --- |
| `audit --repo R --issue N` | JSON 漂移报告，输出到 stdout 或 `--report-out`；同步时退出 0，漂移时退出 1，出错退出 2 |
| `render --repo R --issue N` | 补丁正文（`--out`）、Markdown 计划（`--plan-out`）、报告（`--report-out`）；`--status-cell` 设定新增行的默认状态 |
| `draft --kind main\|sub` | 符合规范的正文骨架；`sub` 需要 `--rfc` 与 `--number` 或 `--repo`（实时解析下一个空闲 `[NNN]`），外加 `--title`、`--dep`、`--status` |
| `check --kind main\|sub` | 契约报告，输入来自 `--body-file` 或 `--repo`/`--issue` 实拉；`--rfc`/`--number` 指定预期元信息值；`--all-subs` 按跟踪表逐个校验 RFC 的全部原生子 issue；`--state` 覆盖解析出的状态以走完整性门禁 |

各小节标题可配置：`--meta-label`、`--count-line`、`--count-unit`、
`--map-label`、`--track-label`、`--tasks-label`、`--numbering-label`、
`--updated-line`、`--progress-label`、`--status-label`。默认值对应中文 RFC 版式
（元信息 / 能力地图 / 子 issue 跟踪 / 任务清单 / 编号对照）。
`--body-file` 加 `--sub-issues-file` 可用本地文件完全离线演练（无需 `--repo`）。

## 依赖

- Python 3.9+，仅标准库。
- `gh` CLI，已认证且对目标仓库有读权限。
- 目标仓库已启用 GitHub Sub-issues（REST `sub_issues` 端点）。

## 非目标

- 不创建子 issue。用 `change-intake` 或 `gh issue create --parent N`。
- 不向远端正文应用编辑；人工审阅计划后执行 `gh issue edit`。
- 不改写状态描述与进度行，只精确标记不一致的状态行与实时开闭计数，交由人工处理。
- 不把旧代子 issue 回填到新契约。`check` 只报告，迁移由人工编辑完成。

## 许可证

Apache-2.0。见 [`LICENSE`](https://github.com/chaos-design/skills/blob/main/skills/rfc-subissue-sync/LICENSE)。

