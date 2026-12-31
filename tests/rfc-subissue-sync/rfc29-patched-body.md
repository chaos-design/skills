> RFC · 原生 issue [#29](https://github.com/chaos-design/astro/issues/29) · 状态：**Open for comments** · 最后更新：2026-12-31

# RFC · ASTRO 功能演进：观测呈现、交互通道与外部数据源

## 0. 元信息

| 项 | 值 |
| --- | --- |
| RFC | [#29](https://github.com/chaos-design/astro/issues/29)（主 RFC，无序号） |
| 状态 | Open for comments；子 issue 逐个推进 |
| 角色 | 唯一父 issue（umbrella → RFC），统一功能地图、编号、决策与验收 |
| 子议题 | 13 项：原生 Sub-issues 10 项（[#26](https://github.com/chaos-design/astro/issues/26) / [#27](https://github.com/chaos-design/astro/issues/27) / [#28](https://github.com/chaos-design/astro/issues/28) / [#31](https://github.com/chaos-design/astro/issues/31) / [#32](https://github.com/chaos-design/astro/issues/32) / [#36](https://github.com/chaos-design/astro/issues/36) / [#37](https://github.com/chaos-design/astro/issues/37) / [#40](https://github.com/chaos-design/astro/issues/40) / [#42](https://github.com/chaos-design/astro/issues/42) / [#43](https://github.com/chaos-design/astro/issues/43)）+ PR #30 同期派生议题 3 项（[#33](https://github.com/chaos-design/astro/issues/33) / [#34](https://github.com/chaos-design/astro/issues/34) / [#35](https://github.com/chaos-design/astro/issues/35)，均已关闭） |
| 关联 PR | [#30](https://github.com/chaos-design/astro/pull/30)（已合并；实现 #27，并同期实现 #33 / #34 / #35） |
| 完成条件 | 十三个子 issue 全部关闭，决策回写，文档与 catalog 同步 |

## 1. 摘要

ASTRO 原本是只读的本地观测台：把各宿主 hook 事件写成 `TraceEvent`，再投影为 RUN HISTORY、Flow 画布、LOG 与 Agent 视图。本 RFC 把原先收敛「原子数据如何呈现」的 umbrella 升级为**覆盖完整功能演进的 RFC**，统一三条主线：

1. **观测呈现**：把捕获事件还原成真实 Agent 数据形态（[#27](https://github.com/chaos-design/astro/issues/27)）、修好 Flow 连线（[#26](https://github.com/chaos-design/astro/issues/26)）、为上下文压缩定义独立原子（[#28](https://github.com/chaos-design/astro/issues/28)）；
2. **交互通道**：补上本地会话读取、Explorer / 输入框 / 文件读取与消息发送能力（[#31](https://github.com/chaos-design/astro/issues/31)）；
3. **外部数据源**：支持配置 API 接口读取数据，并强制标注来源（[#32](https://github.com/chaos-design/astro/issues/32)）。

三条主线共用同一组硬约束：`TraceEvent` 不可变、派生视图、单一真相源、一个概念一个定义、默认关闭的外部能力、来源可辨。

## 2. 动机

- **呈现不完整**：画布节点只显示原子标签/计数，事件正文散落在 LOG / Inspector / 浮层，读者无法按 Agent 真实产出（思考、回复、工具结果、提问）复盘。
- **拓扑不可信**：Flow 有异常连线，waypoints 与 segment-offset 两处已实现的能力未接线；compaction 事件没有独立原子，时间线语义缺失。
- **观测与执行割裂**：控制台只能回答已捕获的 AskUserQuestion，看不到宿主原生会话，不能主动发消息，也不能打开事件里出现的文件路径。
- **接入方式单一**：消息只能来自本机 JSONL；远程部署或外部服务提供数据时没有统一的接口与来源标注，读者无法分清「捕获证据」与「外部数据」。

## 3. 目标 / 非目标

**目标**

- **G1** 用一份 RFC 收敛完整功能地图，明确每个能力的目的、边界、状态与依赖。
- **G2** 统一主/子 issue 的编号、标题、元信息块、状态机与 DoD 模板，消除平行状态。
- **G3** 保持所有呈现是 `TraceEvent` 的派生视图；本地/API 消息是并置补充，且必须标注来源。
- **G4** 让每个子 issue 可独立实施与验收，同时显式标注跨 issue 依赖与冲突面。
- **G5** 决策、风险、开放问题集中记录，避免结论散落在评论与各 issue 正文里。

**非目标**

- **N1** 本 RFC 不替代子 issue 的详细技术设计，不复制其 WBS 与算法细节。
- **N2** 不改变子 issue 的技术方案；#31 / #32 的待决事项仍由各自 issue 拍板。
- **N3** 不合并 PR、不触碰实现分支；本 RFC 只做规划与规范化。
- **N4** 不新增功能；只把已提出的功能整理成完整、可执行、可追溯的集合。

## 4. 完整功能全景

### 4.1 能力地图

| 层 | 能力 | 子议题 | 状态 | 前置 |
| --- | --- | --- | --- | --- |
| 观测呈现 | 真实 Agent 数据形态（思考 / 回复 / 提问） | [#27](https://github.com/chaos-design/astro/issues/27) | ✅ 已关闭（PR #30） | — |
| 观测呈现 | Flow 布线（waypoints / segment-offset） | [#26](https://github.com/chaos-design/astro/issues/26) | 🟡 设计完成 · 待实施 | F0 样本 |
| 观测呈现 | Context Compaction 独立原子 | [#28](https://github.com/chaos-design/astro/issues/28) | 🟡 设计完成 · 待实施 | 与 #27 串行 |
| 交互通道 | 本地会话 + Explorer / 输入框 / 文件读取 + 发送 | [#31](https://github.com/chaos-design/astro/issues/31) | 🔵 设计完成 · 待决 Q1–Q3 | #27 投影链 |
| 数据接入 | 配置 API 接口读取 + 来源标注 | [#32](https://github.com/chaos-design/astro/issues/32) | 🔵 设计完成 · 待决 Q1–Q3 | #31 契约 |
| 观测呈现 | 主子 Agent 归因与 `SUB AGENT` 标记 | [#36](https://github.com/chaos-design/astro/issues/36) | 🟡 设计完成 · 待实施 | #27 投影链 |
| 观测呈现 | 性能面板：当前页面帧率与统一时间量纲 | [#33](https://github.com/chaos-design/astro/issues/33) | ✅ 已关闭（PR #30） | 无 |
| 观测呈现 | 消息时长语义与异常原因可读化 | [#34](https://github.com/chaos-design/astro/issues/34) | ✅ 已关闭（PR #30） | #27 Agent 数据视图 |
| 数据接入 | 捕获历史自动清理（默认 15 天） | [#35](https://github.com/chaos-design/astro/issues/35) | ✅ 已关闭（PR #30） | 无 |
| 观测呈现 | CAPTURED PAYLOAD 一级功能化（50/50 双区 + 投影链解耦） | [#37](https://github.com/chaos-design/astro/issues/37) | ⚪ 规划中（设计完成） | #27 / PR #30 投影链 |
| 观测呈现 | 原子化映射规则页面（Hook → Atom 两段规则可视化 + 本地 / 远程可加载自定义） | [#40](https://github.com/chaos-design/astro/issues/40) | 🔵 设计完成 · 待决 Q1–Q5 | 无硬依赖；与 #26 / #28 / #37 共用文件需串行合并 |
| 采集覆盖 | 子 Agent 会话监控：主 Agent 派生的子 Agent 捕获与呈现 | [#42](https://github.com/chaos-design/astro/issues/42) | 🟢 已实现（PR #46） | #36（[007]）归因契约 + #27 投影链 |
| 采集覆盖 | 完整 Prompt 变更序列：System Prompt / 工具 / 历史 / 记忆变更的捕获、呈现与版本对比（含上下文组成三视图：窗口卡片 / 块状组成 / 分类列表 / 详情弹窗） | [#43](https://github.com/chaos-design/astro/issues/43) | ⚪ 规划 | 逐宿主能力矩阵（Q1 待决）；#36 标记 |

> 状态图例：✅ 已关闭 · 🟡 设计完成待实施 · 🔵 设计完成待决事项 · ⚪ 规划中

### 4.2 架构总览

```mermaid
flowchart TB
  subgraph SRC["数据源（三类，互不覆盖）"]
    T["TraceEvent JSONL<br/>ASTRO_HOME · 捕获证据（真相源）"]
    L["宿主原生会话 JSONL<br/>pi sessions · 本地补充"]
    A["配置的 API 接口<br/>REST 分页 + SSE 增量 · 外部补充"]
  end

  subgraph SVC["service · server/"]
    CAP["既有捕获 /api/stream"]
    MSG["消息源抽象<br/>local-file / api"]
    P["统一派生投影<br/>AgentView / Flow / compaction atom / LocalMessage"]
    SRCBADGE["SourceBadge<br/>source + sourceLabel（强制）"]
  end

  subgraph UI["控制台 · src/"]
    V1["画布 / LOG / 浮层<br/>（#26 / #27 / #28）"]
    V2["Explorer / FileViewer / Composer<br/>（#31）"]
    V3["来源标注与切换<br/>（#32）"]
  end

  T --> CAP --> P --> V1
  L --> MSG --> P
  A --> MSG --> P
  MSG --> SRCBADGE --> V3
  P --> V2
  V2 -->|发送消息| L
```

**来源规则**：`TraceEvent` 永远是证据真相源；本地会话与 API 接口数据只提供捕获之外的补充视图，并**必须**带来源标记（本地捕获 / 接口名或 URL 摘要），不覆盖、不写回捕获事件。

## 5. 设计原则与硬约束

1. **不可变**：`TraceEvent` 原始数据不可改写；所有新呈现是派生视图。
2. **单一真相**：捕获事件优先；本地/API 消息并置标注，不制造第二份执行状态。
3. **一个概念一个定义**：Markdown / 高亮 / 清洗只走 `markdown-preview.ts`；payload→文本只走 `payload-markdown.ts`；live 判定、时间格式、duration 阶梯、原子映射、来源判定各只有一处。
4. **默认关闭**：本地与外部能力默认不启用；部署页受 CORS 白名单约束；文件根默认空、凭据不进浏览器。
5. **来源可辨**：任何非捕获数据必须带 `source` / `sourceLabel`，UI 只读取该字段，不自行猜测。
6. **可独立验收**：每个子 issue 自带 WBS、测试、风险、文档同步与 DoD，可单独关闭。
7. **文档同步**：行为变更完成时 `docs/user-manual-*`、`docs/conventions-*`、`AGENTS.md`、`docs/index.md`、`site/src/docs.ts` 必须一致。

## 6. 子 issue 跟踪（GitHub Sub-issues 镜像）

> 状态以子 issue 元信息块为准；本表是镜像，不另存状态。表中 13 项里 10 项为 GitHub 原生 Sub-issues；#33 / #34 / #35 是 PR #30 同期实现并已关闭的派生议题；#37 / #40 / #43 为规划 / 待决议题，#42 已实现（PR #46）（正文状态行为准）。

| 序号 | 议题 | 状态 | 前置 | 任务 |
| --- | --- | --- | --- | --- |
| [002] | [#27](https://github.com/chaos-design/astro/issues/27) 真实 Agent 数据形态 | ✅ 已关闭（PR #30） | — | [清单](#61-任务清单可勾选) |
| [003] | [#26](https://github.com/chaos-design/astro/issues/26) Flow 布线 | 🟡 设计完成 · 待实施 | F0 样本 | [清单](#61-任务清单可勾选) |
| [004] | [#28](https://github.com/chaos-design/astro/issues/28) Compaction 原子 | 🟡 设计完成 · 待实施 | 与 #27 串行 | [清单](#61-任务清单可勾选) |
| [005] | [#31](https://github.com/chaos-design/astro/issues/31) 本地会话与交互 | 🔵 设计完成 · 待决 Q1–Q3 | #27 投影链 | [清单](#61-任务清单可勾选) |
| [006] | [#32](https://github.com/chaos-design/astro/issues/32) API 接口与来源标注 | 🔵 设计完成 · 待决 Q1–Q3 | #31 契约 | [清单](#61-任务清单可勾选) |
| [007] | [#36](https://github.com/chaos-design/astro/issues/36) 主子 Agent 归因与标记 | 🟡 设计完成 · 待实施 | #27 投影链 | [清单](#61-任务清单可勾选) |
| [007] | [#33](https://github.com/chaos-design/astro/issues/33) 性能面板：当前页面帧率与统一时间量纲 | ✅ 已关闭（PR #30） | 无 | [清单](#61-任务清单可勾选) |
| [008] | [#34](https://github.com/chaos-design/astro/issues/34) 消息时长语义与异常原因可读化 | ✅ 已关闭（PR #30） | #27 | [清单](#61-任务清单可勾选) |
| [009] | [#35](https://github.com/chaos-design/astro/issues/35) 捕获历史自动清理 | ✅ 已关闭（PR #30） | 无 | [清单](#61-任务清单可勾选) |
| [010] | [#37](https://github.com/chaos-design/astro/issues/37) CAPTURED PAYLOAD 一级功能化 | ⚪ 规划中（设计完成） | #27 / PR #30 投影链 | [清单](#61-任务清单可勾选) |
| [011] | [#40](https://github.com/chaos-design/astro/issues/40) 原子化映射规则页面（Hook → Atom 可视化 + 本地 / 远程可加载自定义） | 🔵 设计完成 · 待决 Q1–Q5 | 无硬依赖；与 #26 / #28 / #37 共用文件串行合并 | [清单](#61-任务清单可勾选) |
| [012] | [#42](https://github.com/chaos-design/astro/issues/42) 子 Agent 会话监控：主 Agent 派生的子 Agent 捕获与呈现 | 🟢 已实现（PR #46） | #36（[007]）归因契约 + #27 投影链 | [清单](#61-任务清单可勾选) |
| [013] | [#43](https://github.com/chaos-design/astro/issues/43) 完整 Prompt 变更序列：System Prompt / 工具 / 历史 / 记忆变更的捕获、呈现与版本对比（含上下文组成三视图：窗口卡片 / 块状组成 / 分类列表 / 详情弹窗） | 🟢 已实现（PR #47） | Pi 首个覆盖宿主；#36 标记 | [清单](#61-任务清单可勾选) |

> 编号说明：`[007]` 由 #33 与 #36 双占（沿用各自正文元信息块，见 #37 的编号说明）；`[010]` 归 #37（因 `[007]` 双占、`[008]`/`[009]` 已用）。`[011]`–`[013]` 紧接 `[010]`（#40 起标题不带序号，2026-12-12 owner 决定）。表格按关闭状态排列，不代表 GitHub 原生 Sub-issues 关系。

### 6.1 任务清单（可勾选）

> 进度只在这里勾选；子 issue 的清单是同一批任务的逐项展开，不另存第三份状态。

**[#27] 真实 Agent 数据形态**
- [x] P0-a 样本与验收基线
- [x] P0-b 采集端 messageId 与协议
- [x] P1 派生层 `agent-view.ts`
- [x] P2 呈现组件与样式
- [x] P3 PayloadOverlay 集成
- [x] P4 覆盖率验收与文档同步
- [x] PR #30 合并后关闭 #27（2026-12-01，正文状态行同步）

**[#26] Flow 布线**
- [ ] F0 复现样本与基线测试
- [ ] F1 waypoints 接线
- [ ] F2 segment-offset 接线
- [ ] F3 fallback 权重与坐标预算
- [ ] F4 可观测性与文档
- [ ] DoD 验收

**[#28] Compaction 原子**
- [ ] C0 样本前置
- [ ] C1 原子定义与映射
- [ ] C2 投影与时间线
- [ ] C3 拓扑验证
- [ ] C4 文档与 catalog 同步
- [ ] DoD 验收

**[#31] 本地会话与交互**
- [ ] P0 决策与样本基线（Q1–Q3）
- [ ] P1 本地消息读取
- [ ] P2 文件访问与安全边界
- [ ] P3 发送桥
- [ ] P4 前端数据层
- [ ] P5 Explorer
- [ ] P6 FileViewer
- [ ] P7 Composer
- [ ] P8 集成 / 验收 / 文档

**[#32] API 接口与来源标注**
- [ ] P0 契约与夹具（Q1–Q3）
- [ ] P1 API 客户端
- [ ] P2 消息源抽象
- [ ] P3 前端接入
- [ ] P4 增量跟随与缓存
- [ ] P5 安全验收与文档

**[#36](https://github.com/chaos-design/astro/issues/36) 主子 Agent 归因与标记**
- [ ] P0 · 契约冻结与样本夹具
- [ ] P1 · 单一读取器 `getSubagentAttribution`
- [ ] P2 · 拓扑 / 原子投影消费方迁移
- [ ] P3 · 采集侧映射与镜像一致性
- [ ] P4 · 真实捕获验收与文档

**[#33] 性能面板：当前页面帧率与统一时间量纲**
- [x] 随 PR #30 实现并关闭；正文状态行已同步（2026-12-01）

**[#34] 消息时长语义与异常原因可读化**
- [x] 随 PR #30 实现并关闭；正文状态行已同步（2026-12-01）

**[#35] 捕获历史自动清理（默认 15 天，可配置）**
- [x] 随 PR #30 实现并关闭；正文状态行已同步（2026-12-01）

**[#37] CAPTURED PAYLOAD 一级功能化（50/50 双区布局与投影链解耦）**
- [ ] P0 · 基线截图与契约断言（先红）
- [ ] P1 · 抽出 `PayloadSurface`，`viewMode` 受控化
- [ ] P2 · `buildPayloadDocument` 单一投影与门控迁移
- [ ] P3 · 左栏 50/50 与 `CapturedPayloadPanel` 挂载
- [ ] P4 · 状态切换矩阵、持久化与展开/定位联动
- [ ] P5 · 真实捕获验收、全量门禁与文档同步

**[#40](https://github.com/chaos-design/astro/issues/40) 原子化映射规则页面（Hook → Atom 可视化 + 本地 / 远程可加载自定义）**
- [ ] P0 · v1 schema + 引擎 API + fixture 规则文档 + Q1–Q5 决策回写
- [ ] P1 · `shared/mapping-rules` 引擎与内置导出（差分门禁）
- [ ] P2 · L1 本地文件读写与 `POST /api/mapping-rules`
- [ ] P3 · L2 远程加载（allowlist / TLS / 体积上限 / 来源标注 / 默认关闭）
- [ ] P4 · 「原子化规则」第四画布视图（表 / 图 / 编辑器 / 示例 / 来源 / 设置）
- [ ] P5 · 采集段应用（opt-in，5 s 预算，fail-open）〔Q1〕
- [ ] P6 · 真实捕获验收（隔离 ASTRO_HOME + 本地 / 远程两套规则）与七处文档同步

**[#42](https://github.com/chaos-design/astro/issues/42) 子 Agent 会话监控：主 Agent 派生的子 Agent 捕获与呈现**
- [x] P0 · 逐宿主 spawn 证据调研 + 夹具与决策回写（Q1–Q4）
- [x] P1 · adapter 捕获（首个覆盖宿主；六份镜像一致性）
- [x] P2 · RUN HISTORY 子运行 + `SUB AGENT` 消息类型标记 + 父链接 + live 语义对齐
- [x] P3 · 消息列表主子 Agent 消息切换（只写既有选择状态；Q4 控件形态）
- [x] P4 · 拓扑子域与 Agent 视图消费
- [x] P5 · 真实捕获验收与七处文档同步

**[#43](https://github.com/chaos-design/astro/issues/43) 完整 Prompt 变更序列：System Prompt / 工具 / 历史 / 记忆变更的捕获、呈现与版本对比（含上下文组成三视图）**
- [ ] P0 · 逐宿主能力矩阵 + 夹具与 schema 定案（Q1–Q6 回写，含 `change` / 执行时间 / `window` / `cache` / `blocks` / 三视图控件形态 / 类别词表）
- [ ] P1 · adapter 捕获（首个覆盖宿主；版本序列 + 变更类型 + 执行时间 + 压缩后内容 + 组成块清单）
- [ ] P2 · 呈现管线（上下文窗口卡片 + 块状组成视图 + 分类内容列表 + 内容详情弹窗 + git-diff 风格版本对比 + 主子 Agent 序列预览 + payload 预览 + inspector + Agent 视图）
- [ ] P3 · 子 Agent 标记接入（[012] / #36）
- [ ] P4 · 真实捕获验收与七处文档同步

**进度**：13 个子 issue 中 4 个已关闭（#27 / #33 / #34 / #35）、5 个待实施或待决（#26 / #28 / #31 / #32 / #36）、1 个规划中（#37）、1 个待决 Q1–Q5（#40）、1 个已实现待关闭（#42）、1 个规划（#43）；RFC 完成度以「子 issue 全部关闭」为准，不以设计完成度计。

## 7. 依赖与推进顺序

```mermaid
flowchart LR
  A["#26 布线<br/>独立"] --> M["集成验收"]
  B["#27 Agent 视图<br/>已实现"] --> C["#28 compaction<br/>串行避冲突"]
  B --> D["#31 本地会话 + 交互"]
  B --> F["#36 主子 Agent 归因<br/>设计完成"]
  D --> E["#32 API 接口 + 来源标注"]
  C --> M
  E --> M
```

| 里程碑 | 交付 | 前置 |
| --- | --- | --- |
| M1 | #26 布线修复 + 可复现样本 | 独立 |
| M2 | #28 Compaction 原子 | 与 #27 串行 |
| M3 | #27 合并 PR #30 → 关闭 #27 | ✅ 已完成（2026-12-01） |
| M4 | #31 本地会话与交互 | #27 投影链 + Q1–Q3 拍板 |
| M5 | #32 API 接口与来源标注 | #31 `LocalMessage` 契约 |
| M6 | #33 / #34 / #35 随 PR #30 交付并关闭 | ✅ 已完成（2026-12-01） |
| M7 | #37 CAPTURED PAYLOAD 一级功能化 | ⚪ 规划中；与 #33–#35 改同两文件，串行 |
| M8 | #40 原子化映射规则页面（Q1–Q5 决策回写） | 🔵 待决；无硬依赖，共用文件与 #26 / #28 / #37 串行 |
| M9 | #42 子 Agent 会话监控 | 🟢 已实现（PR #46）；#36（[007]）归因契约 + 逐宿主 spawn 证据表 |
| M10 | #43 完整 Prompt 变更序列（含上下文组成三视图：窗口卡片 / 块状组成 / 分类列表 / 详情弹窗） | ⚪ 规划；逐宿主能力矩阵（Q1）；#36 标记 |

## 8. 跨 issue 决策记录

| # | 决策 | 结论 | 理由 |
| --- | --- | --- | --- |
| D1 | 编号 | 主 RFC 无序号；子议题沿用 `[002]`–`[006]` | 避免破坏既有引用 |
| D2 | #29 角色 | 升级为完整功能 RFC，纳入 #31 / #32 | 功能地图集中 |
| D3 | 父子关系 | #31 / #32 改为 RFC 子议题并已挂接 | 统一跟踪与验收 |
| D4 | 真相源 | `TraceEvent` 不可变；外部数据并置标注 | 捕获证据不可覆盖 |
| D5 | 读写分离 | #31 本地读取 + 发送；#32 只读 + 标注 | 信任边界不同 |
| D6 | 单一定义 | AgentView / LocalMessageView / Markdown 各一处 | 防平行实现 |
| D7 | 安全默认 | 默认关、根空、CORS 白名单、凭据服务端引用 | 不暴露本机数据 |
| D8 | PR #30 | PR 正文未用 `Closes`/`Fixes` 关键词，GitHub 无自动关联；合并后人工关闭相关 issue 并同步正文状态行与本 RFC 镜像 | 事实修正：2026-12-01 核对 `closingIssuesReferences` 为空 |

## 9. 风险与开放问题

| 风险 / 问题 | 归属 | 缓解 |
| --- | --- | --- |
| 发送桥放大控制面 | #31 | 归属会话 + 幂等；Q1–Q3 先拍板 |
| 凭据与 SSRF | #32 | 白名单 + `tokenRef` + TLS 校验 |
| #28 / #27 文件冲突 | RFC | 串行实施（§7） |
| #26 缺复现样本 | #26 | F0 先锁样本与截图 |
| 设计完成 ≠ 已交付 | RFC | 状态机区分四态，勾选只在 §6.1 |

## 10. 验收标准（RFC 完成定义）

- [ ] 十三个子 issue 全部关闭（GitHub 原生 Sub-issues 计数 10/10，含 3 个已关闭派生议题）；
- [ ] 每个子 issue 的 DoD 逐项满足，结论与决策理由已回写；
- [ ] 功能全景与代码实现一致：无平行渲染器、无平行事件分类、无第二份执行状态；
- [ ] 所有非捕获数据带可见来源标注；默认关闭与外部安全边界经测试验证；
- [ ] §12 文档与 catalog 同步完成；`pnpm test` / `typecheck` / `build` / `verify:console-build` / `git diff --check` 全绿；
- [ ] 真实进程验收记录写入对应子 issue（隔离数据根 + 三类数据 + 新消息定位）。

## 11. 子 issue 规范化约定

每个子 issue 必须包含以下结构（按此顺序）：

1. **元信息块**：`> RFC #29 · 子议题 [00N] · 状态：<状态机> · 依赖：<无 / #N>`
2. **标题**：`[00N/设计] 简短功能名`，自定义序号与本节跟踪表一致
3. **背景与问题陈述**（含代码锚点）
4. **目标 / 非目标**
5. **用户场景**
6. **总体架构与数据模型**
7. **接口 / 核心算法**
8. **实现计划（WBS）** + 质量门禁
9. **测试策略**（含负向用例）
10. **风险与缓解**
11. **文档同步清单**
12. **决策记录**（含开放问题）
13. **任务清单（可勾选）**：按 WBS 阶段列出 checkbox，与 RFC §6.1 对齐
14. **DoD**

**状态机**：`规划 → 设计完成 → 待实施 → 已实现 → 已关闭`。状态变化先改子 issue 元信息块，再改本 RFC §6 跟踪表；禁止在评论里维护第三份状态。

## 12. 文档与 catalog 同步清单

- `docs/user-manual-{zh,en}.md`、`docs/conventions-{zh,en}.md`、`AGENTS.md`、`docs/index.md`、`site/src/docs.ts`；
- 按子 issue 追加：`docs/event-protocol-{zh,en}.md`（#28 原子 / #27 messageId）、`docs/deployment-{zh,en}.md`（#31 / #32 安全与配置）、`docs/interaction-hooks-{zh,en}.md`（#31 发送桥若扩展契约）、`README-{zh,en}.md`（能力清单）；
- 新增文档页必须同时登记 `docs/index.md` 与 `site/src/docs.ts`（`sectionBySlug` + `readingOrder`）。

## 13. 附录：编号对照

| 自定义序号 | 原生 issue | 角色 |
| --- | --- | --- |
| — | [#29](https://github.com/chaos-design/astro/issues/29) | RFC（本 issue，无序号） |
| [002] | [#27](https://github.com/chaos-design/astro/issues/27) | Agent 数据视图 |
| [003] | [#26](https://github.com/chaos-design/astro/issues/26) | Flow 布线 |
| [004] | [#28](https://github.com/chaos-design/astro/issues/28) | compaction 原子 |
| [005] | [#31](https://github.com/chaos-design/astro/issues/31) | 本地会话与交互通道 |
| [006] | [#32](https://github.com/chaos-design/astro/issues/32) | 配置 API 接口与来源标注 |
| [007] | [#33](https://github.com/chaos-design/astro/issues/33) | 性能面板（与 #36 双占 `[007]`） |
| [007] | [#36](https://github.com/chaos-design/astro/issues/36) | 主子 Agent 归因与标记（与 #33 双占 `[007]`） |
| [008] | [#34](https://github.com/chaos-design/astro/issues/34) | 消息时长语义与异常原因 |
| [009] | [#35](https://github.com/chaos-design/astro/issues/35) | 捕获历史自动清理 |
| [010] | [#37](https://github.com/chaos-design/astro/issues/37) | CAPTURED PAYLOAD 一级功能化（50/50 双区） |
| [011] | [#40](https://github.com/chaos-design/astro/issues/40) | 原子化映射规则页面（Hook → Atom 可视化 + 本地 / 远程可加载自定义） |
| [012] | [#42](https://github.com/chaos-design/astro/issues/42) | 子 Agent 会话监控（主 Agent 派生的子 Agent 捕获与呈现） |
| [013] | [#43](https://github.com/chaos-design/astro/issues/43) | 完整 Prompt 变更序列（System Prompt / 工具 / 历史 / 记忆变更 + 版本 diff 对比 + 上下文组成三视图） |










