# Interview Quiz

A senior-developer mock-interview drill, defaulting to the **frontend expert +
agent expert** profile. It runs **one question thread at a time** against the
current project and general interview experience, and every session compiles
into one self-contained **comparison HTML report** with a built-in correction
loop.

## Install

```bash
npx skills add https://github.com/chaos-design/skills --skill interview-quiz
```

## What it does

| Step | What it does | Variable (default) |
| --- | --- | --- |
| Setup | detect project stack, resolve focus / count / mix / depth / language | `focus` (`frontend+agent`), `project` (auto-detect), `count` (5), `mix` (mixed), `depth` (senior) |
| Ask | one 选择题 or 问答题, options for MCQs (plausible distractors only) | — |
| Hint | 考点 + 解题思路 — guides the reasoning, never leaks the answer | — |
| Answer | one response per question, recorded verbatim (or `skipped`) | — |
| Reveal | reference answer + explanation side by side; verdict 答对/部分/答错/跳过 | — |
| Feedback | suggestions grounded in the user's own words | — |
| Derived | 0–1 same-format follow-up, graded on its own | — |
| Record | `qNN.json` written to the session folder per closed thread | `out` (`<execution root>/interview-records/<UTC+8 stamp>/`) |
| Build | one self-contained `report.html` | `build_report.py build` |
| Correct | per-question 纠错 editor + JSON export → `apply-corrections` → rebuild | — |

The user may say 结束 / stop at any time — the session is marked
`terminated` and the report is still built. No forced completion.

## Design

- **One thread in flight.** Question N+1 never starts before thread N
  (main + derived) is graded, recorded and closed.
- **Post-answer reveal only.** Hints guide; the reference answer, the
  verdict and the suggestions all happen after the user responds.
- **Grade the actual words.** Partial credit is earned; a skipped
  question stays `skipped` with a `null` answer — the builder and report
  never invent what the user "would have" said.
- **Records are the source of truth.** The HTML is a deterministic build
  (`--date` makes the stamp reproducible). Corrections made in the browser
  are exported as JSON and merged back into the records with an audited
  `corrections` entry, then re-built — the folder stays the single truth.
- **Self-contained output.** No CDN, no web font, no remote image, no
  runtime fetch; opens offline and can be forwarded as-is.

## Report features

- Layout: sticky header (title + toolbar) and a left question index
  (verdict dots, derived counts, click-to-jump with scroll-spy); on narrow
  screens the index collapses to a horizontal strip
- Score header (correct 1 · partial 0.5 · wrong/skipped 0) with
  per-verdict and per-topic breakdowns
- Verdict / topic / type filters
- Card view: side-by-side 我的回答 vs 参考答案, correct option and user's
  pick marked on MCQs, feedback panel, collapsible derived questions
- Table view: one row per item for fast scanning
- 纠错 editor per question (answer / verdict / note, persisted in
  `localStorage`), 还原原始, and 导出纠错 JSON for the merge-back loop
- Light / dark / auto theme

## Usage

Trigger with a natural-language request:

```text
考我前端和 agent 面试题                  # default focus, 5 threads
模拟面试，5 道，偏 agent                  # count=5, focus=agent
出题考我，结束就生成对比报告               # full drill + report
把上次的面试记录生成对比 HTML 并纠错       # build + corrections loop
```

## Commands

```bash
G=skills/interview-quiz/scripts/build_report.py
python3 $G check  <session-dir>
python3 $G build  <session-dir> [--out FILE] [--date 'YYYY-MM-DD HH:MM:SS']
python3 $G apply-corrections <session-dir> corrections.json [--no-rebuild]
```

The record folder layout and the JSON contract are in
[`references/record-schema.md`](https://github.com/chaos-design/skills/blob/main/skills/interview-quiz/references/record-schema.md).

## Defaults

Out of the box the skill: acts as a senior interviewer with the
`frontend+agent` profile, auto-detects the current project and ties at
least one question to it, plans 5 mixed threads, answers in `zh-CN`,
writes records to `<execution root>/interview-records/<UTC+8 stamp>/`
(the root of the directory the skill was invoked in, unchanged by later
subdirectory work), and builds the report on termination. Every default
is overridable in the request.

## Requirements

- `skills/interview-quiz/scripts/build_report.py` runs on Python 3.9+
  standard library only.

## Testing

`tests/interview-quiz/session-frontend-agent/` is a real recorded session
(3 main questions + 1 derived) with its deterministic report:

```bash
python3 -m py_compile skills/interview-quiz/scripts/build_report.py
python3 skills/interview-quiz/scripts/build_report.py check tests/interview-quiz/session-frontend-agent
python3 skills/interview-quiz/scripts/build_report.py build tests/interview-quiz/session-frontend-agent \
  --date "2026-12-13 16:38:00"
```

The CI `interview-quiz` job in `.github/workflows/validate-skills.yml`
runs the same pipeline, proves re-build determinism, and exercises
`apply-corrections` end to end.

## Non-goals

- It does not write the questions' source material from the web; questions
  come from the current project and general interview experience.
- It does not grade essays with a hidden rubric score — the verdict is
  stated openly with the reasoning next to it.
- It does not keep the drill running after 结束.

## License

Apache-2.0. See [`LICENSE`](https://github.com/chaos-design/skills/blob/main/skills/interview-quiz/LICENSE).

