# RFC 子 Issue 同步

让 RFC 主 issue 的正文与其原生 GitHub 子 issue 保持同步。正文是人工维护的
append-only 镜像：元信息计数行、能力地图、跟踪表、可勾选任务块与编号对照表。
新增一个子 issue 需要一次更新全部镜像小节，因为子 issue 自身的正文不够。
本 Skill 审计漂移、在本地渲染缺失的行与任务块，把 `gh issue edit` 留给
人工审阅后执行。

## 安装

```bash
npx skills add https://github.com/chaos-design/skills --skill rfc-subissue-sync
```

## 功能

| 阶段 | 触发 | 结果 |
| --- | --- | --- |
| 审计 | 新增或关闭了子 issue，或你问「RFC 同步了吗」 | JSON 漂移报告：缺失的子 issue、未编号的子 issue、计数行不一致、`[NNN]` 双占。有漂移时退出码 1。 |
| 渲染 | 确认了漂移 | 打补丁的正文文件与 Markdown 同步计划：要追加的行和任务块、计数修正、更新日期、所有需人工确认的项。 |
| 应用 | 计划审阅通过 | 一条 `gh issue edit` 应用补丁正文。对新正文复审计，退出码 0。 |

## 设计

- **子 issue 列表是真相源。** 正文是原生 sub-issue 列表的镜像。漂移即
  「原生子 issue 未被任何镜像小节引用」加上「计数行对不上」。
- **编号只追加、不复用。** 下一个空闲 `[NNN]` 恒为 `max(已用)+1`。空号不回填，
  回填会破坏既有引用；双占编号只标记、不代决。
- **append-only 编辑。** 既有行永不重写。只有计数行与最后更新日期原地变更，
  其余皆为追加，重复运行幂等。
- **本地渲染、人工应用。** 脚本从不写 GitHub。补丁正文与计划都是本地文件，
  应用是人工审阅后的 `gh issue edit`。
- **占位符诚实。** 没有真实取值的单元格一律写 `待补充`，计划逐一点名需要
  人工处理的项（进度行、状态标记、前置依赖）。

## 用法

```bash
S=skills/rfc-subissue-sync/scripts/rfc_subissue_sync.py

python3 $S audit --repo acme/console --issue 29 --pretty
python3 $S render --repo acme/console --issue 29 \
  --out patched-body.md --plan-out sync-plan.md --report-out report.json
python3 $S audit --repo acme/console --issue 29 --body-file patched-body.md
```

| 命令 | 用途 |
| --- | --- |
| `audit --repo R --issue N` | JSON 漂移报告，输出到 stdout 或 `--report-out`；同步时退出 0，漂移时退出 1，出错退出 2 |
| `render --repo R --issue N` | 补丁正文（`--out`）、Markdown 计划（`--plan-out`）、报告（`--report-out`）；`--status-cell` 设定新增行的默认状态 |

各小节标题可配置：`--meta-label`、`--count-line`、`--count-unit`、
`--map-label`、`--track-label`、`--tasks-label`、`--numbering-label`、
`--updated-line`、`--progress-label`。默认值对应中文 RFC 版式
（元信息 / 能力地图 / 子 issue 跟踪 / 任务清单 / 编号对照）。
`--body-file` 与 `--sub-issues-file` 可用本地文件离线演练。

## 依赖

- Python 3.9+，仅标准库。
- `gh` CLI，已认证且对目标仓库有读权限。
- 目标仓库已启用 GitHub Sub-issues（REST `sub_issues` 端点）。

## 非目标

- 不创建子 issue。用 `change-intake` 或 `gh issue create --parent N`。
- 不向远端正文应用编辑；人工审阅计划后执行 `gh issue edit`。
- 不改写状态描述与进度行，只标记待人工处理。

## 许可证

Apache-2.0。见 [`LICENSE`](https://github.com/chaos-design/skills/blob/main/skills/rfc-subissue-sync/LICENSE)。

