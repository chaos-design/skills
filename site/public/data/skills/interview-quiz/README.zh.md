# Interview Quiz（模拟面试刷题）

高级开发模拟面试技能，默认人设为**前端专家 + Agent 专家**。围绕**当前项目**
与通用面试经验**一问一答**：一道选择题或问答题（选择题带选项），先给
**考点 + 解题思路**（只引导推理，不泄答案），用户作答后才揭晓参考答案、
判定（答对 / 部分 / 答错 / 跳过）、基于用户原话给出建议，并可追问一道
同格式的**衍生问题**。用户随时可以说「结束」直接终止。每次会话的记录落盘
到会话文件夹，终止时用一个零依赖 Python 构建器编译成**自包含的对比
HTML 报告**，内置纠错闭环。

## 安装

```bash
npx skills add https://github.com/chaos-design/skills --skill interview-quiz
```

## 能力

| 步骤 | 做什么 | 变量（默认值） |
| --- | --- | --- |
| Setup | 探测项目技术栈，解析 focus / count / mix / depth / 语言 | `focus`（`frontend+agent`）、`project`（自动探测）、`count`（5）、`mix`（混合）、`depth`（senior） |
| 出题 | 一道选择题或问答题；选择题 2–5 个选项，干扰项必须是真实常见错误 | — |
| 提示 | 考点 + 解题思路：只引导推理，绝不泄答案 | — |
| 作答 | 每题一个回答，原样记录（或记为 `skipped`） | — |
| 揭晓 | 参考答案 + 解析，与我的回答并排对比；判定 答对/部分/答错/跳过 | — |
| 点评 | 建议基于用户实际说出的话，不空谈 | — |
| 衍生 | 0–1 道同格式追问，独立判定 | — |
| 记录 | 每个线程关闭时写 `qNN.json` 到会话文件夹 | `out`（`<执行根>/interview-records/<UTC+8 时间戳>/`） |
| 构建 | 生成自包含 `report.html` | `build_report.py build` |
| 纠错 | 逐题纠错编辑器 + 导出 JSON → `apply-corrections` → 重建 | — |

用户随时可以说「结束 / stop」：会话标记为 `terminated`，报告照常生成，
不强行补齐题量。

## 设计

- **单线程在途。** 第 N+1 题永远要等第 N 题线程（主问题 + 衍生）判完、
  记录完、关闭后才开始。
- **先答后揭。** 提示只引导；参考答案、判定、建议都发生在用户作答之后。
- **按原话评分。** 部分分是挣来的；跳过的题保持 `skipped`、答案字段为
  `null`——构建器与报告绝不编造用户「本来想说」的内容。
- **记录是唯一事实源。** HTML 是记录的可复现构建（`--date` 固定时间戳）。
  浏览器里做的纠错导出 JSON，经 `apply-corrections` 合并回记录（带
  `corrections` 审计项）再重建，文件夹始终是单一事实源。
- **产物自包含。** 无 CDN、无 web 字体、无远程图片、无运行时 fetch；
  离线可开，可直接转发。

## 报告功能

- 布局：常驻 header（标题 + 工具栏）+ 左侧题目索引（判定圆点、衍生题
  数、点击跳转、滚动高亮）；窄屏时索引折叠为横向滚动条
- 得分头部（答对 1 · 部分 0.5 · 答错/跳过 0）+ 判定与主题分布
- 判定 / 主题 / 题型过滤
- 卡片视图：我的回答 vs 参考答案并排；选择题标出正确项与我的选择；
  点评区；衍生问题折叠区
- 全表对比视图：每题一行，快速扫读
- 逐题纠错编辑器（回答 / 判定 / 备注，存 `localStorage`）、还原原始、
  导出纠错 JSON 走合并回写闭环
- 浅色 / 深色 / 自动主题

## 用法

自然语言触发：

```text
考我前端和 agent 面试题                  # 默认 focus，5 题
模拟面试，5 道，偏 agent                  # count=5, focus=agent
出题考我，结束就生成对比报告               # 完整流程 + 报告
把上次的面试记录生成对比 HTML 并纠错       # 构建 + 纠错闭环
```

## 命令

```bash
G=skills/interview-quiz/scripts/build_report.py
python3 $G check  <会话目录>
python3 $G build  <会话目录> [--out FILE] [--date 'YYYY-MM-DD HH:MM:SS']
python3 $G apply-corrections <会话目录> corrections.json [--no-rebuild]
```

记录文件夹布局与 JSON 契约见
[`references/record-schema.md`](https://github.com/chaos-design/skills/blob/main/skills/interview-quiz/references/record-schema.md)。

## 默认行为

开箱即用：以 `frontend+agent` 人设为高级面试官，自动探测当前项目并至少
出一题项目相关题，计划 5 道混合题，`zh-CN` 作答，记录写入
`<执行根>/interview-records/<UTC+8 时间戳>/`（执行根 = 技能被调用时所在的
项目根目录；后续在子目录里工作不会改变记录位置），终止时构建报告。
所有默认值都可在请求中覆盖。

## 依赖

- `skills/interview-quiz/scripts/build_report.py` 仅需 Python 3.9+ 标准库。

## 测试

`tests/interview-quiz/session-frontend-agent/` 是一份真实录制的会话
（3 道主问题 + 1 道衍生）及其确定性报告：

```bash
python3 -m py_compile skills/interview-quiz/scripts/build_report.py
python3 skills/interview-quiz/scripts/build_report.py check tests/interview-quiz/session-frontend-agent
python3 skills/interview-quiz/scripts/build_report.py build tests/interview-quiz/session-frontend-agent \
  --date "2026-12-13 16:38:00"
```

`.github/workflows/validate-skills.yml` 里的 CI `interview-quiz` job 跑
同样的流水线，验证重建确定性与 `apply-corrections` 全链路。

## 非目标

- 不从网上抓题源；题目来自当前项目与通用面试经验。
- 不用隐藏 rubric 给问答题打分——判定与理由一起公开。
- 用户说「结束」后不再继续出题。

## 许可证

Apache-2.0，见 [`LICENSE`](https://github.com/chaos-design/skills/blob/main/skills/interview-quiz/LICENSE)。

