#!/usr/bin/env python3
"""Audit an RFC issue body's mirror sections against its native sub-issues,
and render a patched body locally for review.

An RFC umbrella issue tracks its sub-issues as native GitHub sub-issues,
while its body is a manually curated append-only mirror: a meta count
line, a capability map, a tracking table, tickable task-list blocks and a
numbering table. Adding one sub-issue requires updating every mirror
section in one pass; the sub-issue's own body is not enough. This script
reports what drifted and renders the missing rows and blocks as a local
file. It never writes to GitHub; applying the edits is a reviewed
`gh issue edit` by a human.

Python 3.9+, standard library only. GitHub reads go through the `gh` CLI.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

UTC8 = timezone(timedelta(hours=8))

ISSUE_REF = re.compile(r"issues/(\d+)")
NUM_ROW = re.compile(r"^\|\s*\[(\d{3})\]\s*\|\s*\[?#?(\d+)")
TITLE_NUM = re.compile(r"^\[(\d{3})[/・]\s*")
TITLE_PREFIX = re.compile(r"^\s*\[\d{3}[\]/・·:：\s]")
TASK_BLOCK = re.compile(r"^\*\*\[#(\d+)\]")
TABLE_SEP = re.compile(r"^\|[\s:|-]+\|?\s*$")
HEADING = re.compile(r"^(#{1,6})\s+(.*)$")
CLOSED_MARKERS = ("已关闭", "✅", "closed")

SYNC_LABEL_DEFAULTS = {
    "meta_label": "元信息",
    "count_line": "子议题",
    "count_unit": "项",
    "map_label": "能力地图",
    "track_label": "子 issue 跟踪",
    "tasks_label": "任务清单",
    "numbering_label": "编号对照",
    "updated_line": "最后更新",
    "progress_label": "进度",
    "status_label": "状态",
}


def now_stamp() -> str:
    return datetime.now(UTC8).strftime("%Y-%m-%d %H:%M:%S")


def fail(msg: str) -> "NoReturn":
    """Print an error and exit 2 (0=in-sync/pass, 1=drift/fail, 2=error)."""
    print(f"error: {msg}", file=sys.stderr)
    sys.exit(2)


def gh_json(api_path: str, attempts: int = 3):
    last_error = ""
    for attempt in range(attempts):
        try:
            out = subprocess.run(
                ["gh", "api", api_path], capture_output=True, text=True, check=False
            )
        except FileNotFoundError:
            fail(
                "gh CLI not found; install it from https://cli.github.com/ "
                "and authenticate with `gh auth login`"
            )
        if out.returncode == 0:
            try:
                return json.loads(out.stdout)
            except json.JSONDecodeError as exc:
                fail(f"gh api {api_path} returned non-JSON output: {exc}")
        last_error = out.stderr.strip() or out.stdout.strip()
        if attempt < attempts - 1:
            time.sleep(1.5 * (attempt + 1))
    fail(f"gh api {api_path} failed: {last_error}")


def gh_paginated(api_path: str) -> list:
    """Fetch every page of a list endpoint (GitHub caps per_page at 100)."""
    items = []
    sep = "&" if "?" in api_path else "?"
    page = 1
    while True:
        batch = gh_json(f"{api_path}{sep}per_page=100&page={page}")
        if not isinstance(batch, list):
            return batch
        items.extend(batch)
        if len(batch) < 100:
            break
        page += 1
    return items


def offline_args(repo, issue) -> argparse.Namespace:
    return argparse.Namespace(
        repo=repo,
        issue=issue,
        body_file=None,
        sub_issues_file=None,
        **SYNC_LABEL_DEFAULTS,
    )


def fetch(repo: str, issue: int, args: argparse.Namespace):
    """Return (body, subs). Sub-items are dicts with number/title/state/html_url."""
    if args.body_file:
        try:
            body = Path(args.body_file).read_text(encoding="utf-8")
        except OSError as exc:
            fail(f"--body-file: {exc.strerror or exc}: {args.body_file}")
    else:
        body = gh_json(f"repos/{repo}/issues/{issue}").get("body")
        if body is None:
            fail(f"{repo}#{issue} has an empty body; nothing to audit or render")
    if args.sub_issues_file:
        try:
            raw = json.loads(Path(args.sub_issues_file).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            fail(f"--sub-issues-file: {exc}")
    else:
        raw = gh_paginated(f"repos/{repo}/issues/{issue}/sub_issues")
    subs = []
    for i, s in enumerate(raw):
        try:
            number = int(s["number"])
        except (KeyError, TypeError, ValueError):
            fail(
                f"--sub-issues-file entry {i} has no usable 'number' field: {s!r}"
            )
        fallback = (
            f"https://github.com/{repo}/issues/{number}" if repo else f"#{number}"
        )
        subs.append(
            {
                "number": number,
                "title": s.get("title") or "",
                "state": s.get("state", "open"),
                "html_url": s.get("html_url") or fallback,
            }
        )
    subs.sort(key=lambda s: s["number"])
    return body, subs


def section(lines, label: str):
    """Index range (start, end) of the first heading containing label."""
    for i, ln in enumerate(lines):
        m = HEADING.match(ln)
        if m and label in m.group(2):
            lvl = len(m.group(1))
            j = i + 1
            while j < len(lines):
                m2 = HEADING.match(lines[j])
                if m2 and len(m2.group(1)) <= lvl:
                    break
                j += 1
            return i, j
    return None, None


def row_issues(lines, start, end) -> set:
    """Issue numbers referenced by table rows (issue links or [NNN] rows)."""
    out = set()
    if start is None:
        return out
    for ln in lines[start : min(end, len(lines))]:
        if not ln.lstrip().startswith("|"):
            continue
        out.update(int(m) for m in ISSUE_REF.findall(ln))
        m = NUM_ROW.match(ln.strip())
        if m:
            out.add(int(m.group(2)))
    return out


def last_table_row(lines, start, end):
    idx = None
    for i in range(start, min(end, len(lines))):
        if lines[i].lstrip().startswith("|"):
            idx = i
    return idx


def table_cols(lines, start, end) -> int:
    for i in range(start, min(end, len(lines))):
        if TABLE_SEP.match(lines[i].strip()):
            return len(lines[i].strip().strip("|").split("|"))
    return None


def pad_cells(cells: list, n: int) -> list:
    cells = [c if c else "待补充" for c in cells]
    while len(cells) < n:
        cells.append("待补充")
    return cells[:n]


def table_rows(lines, start, end):
    """Return (header_cells, [(raw_line, cells)]) for the first table in range."""
    if start is None:
        return None, []
    header = None
    rows = []
    for i in range(start, min(end, len(lines))):
        raw = lines[i].strip()
        if not raw.startswith("|") or TABLE_SEP.match(raw):
            continue
        cells = [c.strip() for c in raw.strip("|").split("|")]
        if header is None:
            header = cells
            continue
        rows.append((raw, cells))
    return header, rows


def status_for_issue(lines, start, end, issue_num: int, status_label: str):
    """Read the status cell of an issue's row in a mirror table."""
    header, rows = table_rows(lines, start, end)
    if not header:
        return None
    col = next((i for i, c in enumerate(header) if status_label in c), None)
    if col is None:
        return None
    for raw, cells in rows:
        refs = [int(m) for m in ISSUE_REF.findall(raw)]
        m = NUM_ROW.match(raw)
        if m:
            refs.append(int(m.group(2)))
        if issue_num in refs and col < len(cells):
            return cells[col]
    return None


def status_drift(lines, ranges, subs, status_label: str) -> list:
    """Flag mirror status cells that contradict the live open/closed state."""
    out = []
    for s in subs:
        live_closed = s["state"] == "closed"
        for key in ("map", "track"):
            start, end = ranges[key]
            cell = status_for_issue(lines, start, end, s["number"], status_label)
            if cell is None:
                continue
            marked_closed = any(mk.lower() in cell.lower() for mk in CLOSED_MARKERS)
            if live_closed and not marked_closed:
                out.append(
                    {
                        "issue": s["number"],
                        "state": s["state"],
                        "where": key,
                        "status_cell": cell,
                        "problem": "closed sub-issue is not marked closed in the mirror",
                    }
                )
            elif not live_closed and marked_closed:
                out.append(
                    {
                        "issue": s["number"],
                        "state": s["state"],
                        "where": key,
                        "status_cell": cell,
                        "problem": "open sub-issue is marked closed in the mirror",
                    }
                )
    return out


def analyze(args, body: str, subs: list) -> dict:
    lines = body.splitlines()
    native = {s["number"] for s in subs}
    main = args.issue

    ranges = {
        "meta": section(lines, args.meta_label),
        "map": section(lines, args.map_label),
        "track": section(lines, args.track_label),
        "tasks": section(lines, args.tasks_label),
        "numbering": section(lines, args.numbering_label),
    }
    sections_missing = sorted(k for k, (s, _) in ranges.items() if s is None)

    body_refs = set()
    for ln in lines:
        body_refs.update(int(m) for m in ISSUE_REF.findall(ln))
    body_refs.discard(main)

    missing_from_body = sorted(native - body_refs)
    body_only = sorted(body_refs - native)

    # Numbering: [NNN] values from [NNN] table rows in track + numbering
    # sections, plus [NNN] title prefixes on the sub-issues themselves.
    num_pairs = []
    for key in ("track", "numbering"):
        s, e = ranges[key]
        for ln in lines[s : min(e, len(lines))] if s is not None else []:
            m = NUM_ROW.match(ln.strip())
            if m:
                num_pairs.append((m.group(1), int(m.group(2))))
    assigned = {}
    shared = {}
    for n, issue in num_pairs:
        assigned[issue] = n
        shared.setdefault(n, set()).add(issue)
    for s in subs:
        m = TITLE_NUM.match(s["title"])
        if m and s["number"] not in assigned:
            assigned[s["number"]] = m.group(1)
    used = {n for n, _ in num_pairs} | set(assigned.values())

    unnumbered = sorted(native - set(assigned))
    next_base = max((int(n) for n in used), default=0) + 1
    for i, n in enumerate(unnumbered):
        assigned[n] = f"{next_base + i:03d}"
    # The next new sub-issue must not collide with the number queued for a
    # currently unnumbered native sub-issue.
    next_free = next_base + len(unnumbered)

    declared = None
    count_idx = None
    s, e = ranges["meta"]
    if s is not None:
        for i in range(s, min(e, len(lines))):
            if args.count_line in lines[i]:
                count_idx = i
                m = re.search(r"(\d+)\s*" + re.escape(args.count_unit), lines[i])
                if m:
                    declared = int(m.group(1))
                break
    count_line_missing = ranges["meta"][0] is not None and declared is None
    in_body = len(body_refs)
    expected = len(body_refs | native)

    updated_idx = None
    for i, ln in enumerate(lines):
        if args.updated_line in ln:
            updated_idx = i
            break

    task_refs = set()
    s, e = ranges["tasks"]
    if s is not None:
        for ln in lines[s : min(e, len(lines))]:
            m = TASK_BLOCK.match(ln.strip())
            if m:
                task_refs.add(int(m.group(1)))

    sec_missing = {
        "map": sorted(native - row_issues(lines, *ranges["map"])),
        "track": sorted(native - row_issues(lines, *ranges["track"])),
        "numbering": sorted(
            native
            - {
                int(m.group(2))
                for ln in lines[ranges["numbering"][0] : min(ranges["numbering"][1], len(lines))]
                if (m := NUM_ROW.match(ln.strip()))
            }
            if ranges["numbering"][0] is not None
            else native
        ),
        "tasks": sorted(native - task_refs),
    }

    status_mismatches = status_drift(lines, ranges, subs, args.status_label)

    return {
        "lines": lines,
        "ends_with_newline": body.endswith("\n"),
        "ranges": ranges,
        "native": native,
        "subs": subs,
        "body_refs": body_refs,
        "missing_from_body": missing_from_body,
        "body_only": body_only,
        "assigned": assigned,
        "shared": {k: sorted(v) for k, v in sorted(shared.items())},
        "unnumbered": unnumbered,
        "next_free": f"{next_free:03d}",
        "declared": declared,
        "count_idx": count_idx,
        "count_line_missing": count_line_missing,
        "expected": expected,
        "updated_idx": updated_idx,
        "sec_missing": sec_missing,
        "sections_missing": sections_missing,
        "status_mismatches": status_mismatches,
    }


def build_report(args, plan: dict) -> dict:
    subs = [
        {
            "number": s["number"],
            "title": s["title"],
            "state": s["state"],
            "html_url": s["html_url"],
            "in_body": s["number"] in plan["body_refs"],
            "numbered": s["number"] in plan["assigned"],
            "assigned_number": plan["assigned"].get(s["number"]),
        }
        for s in plan["subs"]
    ]
    section_missing = {k: v for k, v in plan["sec_missing"].items() if v}
    has_drift = bool(
        plan["missing_from_body"]
        or section_missing
        or plan["unnumbered"]
        or plan["sections_missing"]
        or plan["count_line_missing"]
        or plan["declared"] not in (None, plan["expected"])
        or plan["status_mismatches"]
    )
    return {
        "repo": args.repo or "local",
        "issue": args.issue,
        "generated_at": now_stamp(),
        "native_sub_issues": subs,
        "body_only_issues": plan["body_only"],
        "counts": {
            "declared": plan["declared"],
            "in_body": len(plan["body_refs"]),
            "native": len(plan["native"]),
            "native_open": sum(1 for s in plan["subs"] if s["state"] != "closed"),
            "native_closed": sum(1 for s in plan["subs"] if s["state"] == "closed"),
            "expected": plan["expected"],
            "mismatch": plan["declared"] is not None
            and plan["declared"] != plan["expected"],
        },
        "drift": {
            "missing_from_body": plan["missing_from_body"],
            "missing_from_sections": {
                "map": plan["sec_missing"]["map"],
                "track": plan["sec_missing"]["track"],
                "numbering": plan["sec_missing"]["numbering"],
                "tasks": plan["sec_missing"]["tasks"],
            },
            "unnumbered": plan["unnumbered"],
            "next_free_number": plan["next_free"],
            "shared_numbers": {
                k: sorted(v) for k, v in sorted(plan["shared"].items()) if len(v) > 1
            },
            "status_mismatches": plan["status_mismatches"],
            "count_line_missing": plan["count_line_missing"],
            "sections_not_found": plan["sections_missing"],
            "present": has_drift,
        },
    }


def short_title(sub: dict) -> str:
    return re.sub(r"^\[\d{3}[/・]\s*", "", sub["title"]).strip()


def render(args, plan: dict) -> tuple:
    """Return (patched_text, edits). edits: list of (where, action, snippet)."""
    lines = list(plan["lines"])
    edits = []
    inserts = []  # (line_index, [lines])
    today = now_stamp()[:10]
    url = lambda s: s["html_url"]

    for key, label_name, cell_factory in (
        (
            "map",
            "能力地图",
            lambda s: [
                "待补充",
                short_title(s),
                f"[#{s['number']}]({url(s)})",
                args.status_cell,
                "待补充",
            ],
        ),
        (
            "track",
            "子 issue 跟踪",
            lambda s: [
                f"[{plan['assigned'][s['number']]}]",
                f"[#{s['number']}]({url(s)}) {short_title(s)}",
                args.status_cell,
                "待补充",
                track_task_link(lines, plan),
            ],
        ),
        (
            "numbering",
            "编号对照",
            lambda s: [
                f"[{plan['assigned'][s['number']]}]",
                f"[#{s['number']}]({url(s)})",
                short_title(s),
            ],
        ),
    ):
        s, e = plan["ranges"][key]
        if s is None:
            continue
        n_cols = table_cols(lines, s, e) or 3
        anchor = last_table_row(lines, s, e)
        if anchor is None:
            continue
        for num in plan["sec_missing"][key]:
            sub = next(x for x in plan["subs"] if x["number"] == num)
            row = "| " + " | ".join(pad_cells(cell_factory(sub), n_cols)) + " |"
            inserts.append((anchor + 1, [row]))
            edits.append(
                (
                    label_name,
                    f"append table row for #{num} ([{plan['assigned'][num]}])",
                    row,
                )
            )

    # Task blocks: one tickable block per sub-issue missing from the task list.
    s, e = plan["ranges"]["tasks"]
    if s is not None and plan["sec_missing"]["tasks"]:
        progress = None
        pat = re.compile(r"^\*\*" + re.escape(args.progress_label))
        for i in range(s, min(e, len(lines))):
            if pat.match(lines[i].strip()):
                progress = i
                break
        anchor = progress if progress is not None else e
        block_groups = []
        for num in plan["sec_missing"]["tasks"]:
            sub = next(x for x in plan["subs"] if x["number"] == num)
            block_groups.append(
                [
                    f"**[#{num}]({sub['html_url']}) {short_title(sub)}**",
                    "- [ ] 待补充",
                    "- [ ] DoD 验收",
                ]
            )
            edits.append(
                (
                    "任务清单",
                    f"append task block for #{num} ([{plan['assigned'][num]}])",
                    "\n".join(block_groups[-1]),
                )
            )
        if block_groups:
            flat = []
            for g in block_groups:
                flat.extend(g)
                flat.append("")
            if progress is not None and lines[progress - 1].strip() == "":
                inserts.append((progress, flat))
            else:
                inserts.append((anchor, [""] + flat))

    # Count line and updated date: the only non-append mechanical edits.
    if plan["declared"] is not None and plan["declared"] != plan["expected"]:
        i = plan["count_idx"]
        lines[i] = re.sub(
            r"(\d+)\s*" + re.escape(args.count_unit),
            f"{plan['expected']} {args.count_unit}",
            lines[i],
            count=1,
        )
        edits.append(
            (
                "元信息",
                "raise the sub-issue count on the count line",
                lines[i],
            )
        )
    if plan["updated_idx"] is not None:
        i = plan["updated_idx"]
        m = re.search(
            re.escape(args.updated_line) + r"(\s*[:：]\s*)(\d{4}-\d{2}-\d{2})",
            lines[i],
        )
        if m and m.group(2) != today:
            lines[i] = (
                lines[i][: m.start()]
                + args.updated_line
                + m.group(1)
                + today
                + lines[i][m.end() :]
            )
            edits.append(("last-updated line", "refresh the date to " + today, lines[i]))

    # Apply inserts from the bottom up; merge same-index blocks in their
    # planned order so multiple appended rows stay in ascending order.
    by_idx = {}
    for idx, blk in inserts:
        by_idx.setdefault(idx, []).extend(blk)
    for idx in sorted(by_idx, reverse=True):
        lines[idx:idx] = by_idx[idx]
    return "\n".join(lines) + ("\n" if plan["ends_with_newline"] else ""), edits


def track_task_link(lines, plan: dict) -> str:
    s, e = plan["ranges"]["track"]
    m = re.search(r"\[清单\]\(([^)]+)\)", "\n".join(lines[s:e]))
    return f"[清单]({m.group(1)})" if m else "—"


# --------------------------------------------------------------------------
# Convention contract (from RFC history): draft + check
# --------------------------------------------------------------------------

STATE_MACHINE = ["规划", "设计完成", "待实施", "已实现", "已关闭"]
STATE_SPLIT = re.compile(r"[\s·⚪🟡🔵🟢✅🟣🔴🟠（）()]+")


def state_token(raw: str):
    return next((t for t in STATE_SPLIT.split(raw) if t in STATE_MACHINE), None)


def check_draft_title(title):
    if title and TITLE_PREFIX.match(title):
        fail(
            "title must be a short capability name without a [NNN] prefix; "
            "numbering belongs to the meta block and the RFC tracking table"
        )


# Sub-issue contract: (check id, heading label). Tuples of labels are ORed.
SUB_LABELS = [
    ("meta-section", "元信息"),
    ("background", "背景"),
    ("goals", "目标"),
    ("non-goals", "非目标"),
    ("scenarios", "场景"),
    ("architecture", "架构"),
    ("interface-algorithm", ("接口", "算法")),
    ("wbs", ("实现计划", "WBS")),
    ("testing", "测试"),
    ("risk", "风险"),
    ("docs-sync", "文档同步"),
    ("decisions", "决策"),
    ("task-list", "任务清单"),
    ("dod", ("DoD", "验收")),
]

MAIN_LABELS = [
    ("meta", "元信息"),
    ("abstract", "摘要"),
    ("motivation", "动机"),
    ("goals", "目标"),
    ("non-goals", "非目标"),
    ("capability-map", "能力地图"),
    ("architecture", "架构"),
    ("principles", "设计原则"),
    ("tracking", "跟踪"),
    ("task-list", "任务清单"),
    ("dependencies", "依赖"),
    ("decisions", "决策"),
    ("risk", "风险"),
    ("acceptance", "验收"),
    ("convention", "规范化"),
    ("docs-sync", "文档"),
    ("numbering", "编号对照"),
]

CONVENTION_SECTION = """每个子 issue 必须包含以下结构（按此顺序）：

1. **元信息块**：`> RFC #<N> · 子议题 [00N] · 状态：<状态机> · 依赖：<无 / #N>`
2. **标题**：简短功能名，不带序号；序号只出现在元信息块与 RFC 跟踪表
3. **背景与问题陈述**（含代码锚点）
4. **目标 / 非目标**
5. **用户场景**
6. **总体架构与数据模型**
7. **接口 / 核心算法**
8. **实现计划（WBS）+ 质量门禁**
9. **测试策略**（含负向用例）
10. **风险与缓解**
11. **文档同步清单**
12. **决策记录**（含开放问题）
13. **任务清单（可勾选）**：按 WBS 阶段列出 checkbox，与 RFC §6.1 对齐
14. **验收标准（DoD）**

**状态机**：`规划 → 设计完成 → 待实施 → 已实现 → 已关闭`。状态变化先改子 issue 元信息块，再改本 RFC §6 跟踪表；禁止在评论里维护第三份状态。"""


def draft_main(args) -> str:
    check_draft_title(args.title)
    self_ref = (
        f"[#{args.rfc}](https://github.com/{args.repo}/issues/{args.rfc})"
        if args.repo
        else f"#{args.rfc}"
    )
    title = args.title or "<功能名>"
    today = now_stamp()[:10]
    out = [
        f"> RFC · 原生 issue {self_ref} · 状态：**Open for comments** · 最后更新：{today}",
        "",
        f"# RFC · {title}",
        "",
        "## 0. 元信息",
        "",
        "| 项 | 值 |",
        "| --- | --- |",
        f"| RFC | {self_ref}（主 RFC，无序号） |",
        "| 状态 | Open for comments；子 issue 逐个推进 |",
        "| 角色 | 唯一父 issue（umbrella → RFC），统一功能地图、编号、决策与验收 |",
        "| 子议题 | 0 项 |",
        f"| 完成条件 | 子 issue 全部关闭，决策回写，文档与 catalog 同步 |",
        "",
        "## 1. 摘要",
        "待补充",
        "",
        "## 2. 动机",
        "待补充",
        "",
        "## 3. 目标 / 非目标",
        "**目标**：待补充。 **非目标**：待补充。",
        "",
        "## 4. 完整功能全景",
        "### 4.1 能力地图",
        "",
        "| 层 | 能力 | 子议题 | 状态 | 前置 |",
        "| --- | --- | --- | --- | --- |",
        "",
        "> 状态图例：⚪ 规划中 · 🟡 设计完成 · 待实施 · 🔵 设计完成 · 待决事项 · ✅ 已关闭",
        "",
        "### 4.2 架构总览",
        "待补充",
        "",
        "## 5. 设计原则与硬约束",
        "待补充",
        "",
        "## 6. 子 issue 跟踪（GitHub Sub-issues 镜像）",
        "",
        "| 序号 | 议题 | 状态 | 前置 | 任务 |",
        "| --- | --- | --- | --- | --- |",
        "",
        "### 6.1 任务清单（可勾选）",
        "",
        "待补充（每个子 issue 一个任务块）",
        "",
        "## 7. 依赖与推进顺序",
        "待补充",
        "",
        "## 8. 跨 issue 决策记录",
        "",
        "| # | 决策 | 结论 | 理由 |",
        "| --- | --- | --- | --- |",
        "",
        "## 9. 风险与开放问题",
        "",
        "| 风险 / 问题 | 归属 | 缓解 |",
        "| --- | --- | --- |",
        "",
        "## 10. 验收标准（RFC 完成定义）",
        "",
        "- [ ] 全部子 issue 关闭",
        "- [ ] 每个子 issue 的 DoD 逐项满足，结论与决策理由已回写",
        "- [ ] 文档与 catalog 同步完成",
        "",
        "## 11. 子 issue 规范化约定",
        "",
        CONVENTION_SECTION,
        "",
        "## 12. 文档与 catalog 同步清单",
        "待补充",
        "",
        "## 13. 附录：编号对照",
        "",
        "| 自定义序号 | 原生 issue | 角色 |",
        "| --- | --- | --- |",
        f"| — | {self_ref} | RFC（本 issue，无序号） |",
    ]
    return "\n".join(out) + "\n"


def draft_sub(args) -> str:
    if args.rfc is None:
        fail("draft --kind sub requires --rfc <RFC issue number>")
    check_draft_title(args.title)
    if state_token(args.status) is None:
        fail(
            "--status must name a state-machine value: "
            + " → ".join(STATE_MACHINE)
        )
    if args.number:
        try:
            number_value = int(args.number)
        except ValueError:
            fail(f"--number must be an integer, got {args.number!r}")
        if number_value <= 0:
            fail("--number must be positive")
    elif args.repo:
        offline = offline_args(args.repo, args.rfc)
        body, subs = fetch(args.repo, args.rfc, offline)
        plan = analyze(offline, body, subs)
        number_value = int(plan["next_free"])
        print(
            f"draft: resolved next free number [{number_value:03d}] from RFC #{args.rfc}",
            file=sys.stderr,
        )
    else:
        fail(
            "draft --kind sub requires --number <NNN> (take the next free number "
            "from `audit`), or --repo + --rfc to resolve it live"
        )
    number = f"{number_value:03d}"
    status = args.status
    out = [
        f"> RFC #{args.rfc} · 子议题 [{number}] · 状态：**{status}** · 依赖：{args.dep}",
        f"> 编号说明：`[{number}]` 为下一个空闲序号；issue 标题不带序号，序号只出现在元信息块与 RFC 跟踪表。",
        "",
        f"# {args.title or '<简短功能名>'}",
        "",
        "## 0. 元信息",
        "待补充（对齐说明、共享文件与串行约束）",
        "",
        "## 1. 背景与问题陈述",
        "待补充（含代码锚点）",
        "",
        "## 2. 目标 / 非目标",
        "待补充",
        "",
        "## 3. 用户场景",
        "待补充",
        "",
        "## 4. 总体架构与数据模型",
        "待补充",
        "",
        "## 5. 接口 / 核心算法",
        "待补充",
        "",
        "## 6. 实现计划（WBS）与质量门禁",
        "待拆解（阶段依赖、质量门禁随设计补充）",
        "",
        "## 7. 测试策略（含负向用例）",
        "待补充",
        "",
        "## 8. 风险与缓解",
        "待补充",
        "",
        "## 9. 文档同步清单",
        "待补充",
        "",
        "## 10. 决策记录（含开放问题）",
        "",
        "| # | 决策 | 结论 | 理由 |",
        "| --- | --- | --- | --- |",
        "",
        "## 11. 任务清单（可勾选，与 RFC §6.1 对齐）",
        "",
        "- [ ] 待拆解",
        "- [ ] DoD 验收",
        "",
        "## 12. 验收标准（DoD）",
        "",
        "- [ ] 待补充",
    ]
    return "\n".join(out) + "\n"


def heading_text(body: str):
    return [HEADING.match(ln).group(2) for ln in body.splitlines() if HEADING.match(ln)]


def parse_meta(body: str):
    pat = re.compile(r"RFC #(\d+) · 子议题 \[(\d{3})\] · 状态：(.*?)(?:\s*·\s*依赖|。|$)")
    for ln in body.splitlines()[:5]:
        head = re.sub(r"\[!INFO\]", " ", ln).replace("**", "").lstrip("> ").strip()
        m = pat.search(head)
        if m:
            raw = m.group(3).strip()
            state = state_token(raw)
            return {"rfc": int(m.group(1)), "number": m.group(2), "raw_state": raw, "state": state}
    return None


def order_violations(heads, labels_spec) -> list:
    positions = []
    for name, label in labels_spec:
        labels = label if isinstance(label, tuple) else (label,)
        idx = next((i for i, h in enumerate(heads) if any(p in h for p in labels)), None)
        if idx is not None:
            positions.append((name, idx))
    violations = []
    high = -1
    last = None
    for name, idx in positions:
        if idx < high:
            violations.append(f"{name} after {last}")
        else:
            high = idx
            last = name
    return violations


def check_sub(body: str, title=None, number=None, state=None, issue=None, rfc=None) -> dict:
    checks = []

    def add(cid, ok, detail):
        checks.append({"id": cid, "ok": bool(ok), "detail": detail})

    meta = parse_meta(body)
    if meta:
        add("meta-block", True, f"RFC #{meta['rfc']} 子议题 [{meta['number']}]")
        if rfc is not None:
            ok = meta["rfc"] == int(rfc)
            add(
                "rfc-match",
                ok,
                f"meta RFC #{meta['rfc']} " + ("matches" if ok else f"!= expected RFC #{rfc}"),
            )
        if number is not None:
            ok = meta["number"] == f"{int(number):03d}"
            add(
                "number-match",
                ok,
                f"meta [{meta['number']}] "
                + ("matches" if ok else f"!= expected [{int(number):03d}]"),
            )
        else:
            add("number-match", True, f"no expected number supplied; meta [{meta['number']}]")
        effective = state or meta["state"]
        add("state-valid", effective in STATE_MACHINE, f"状态：{meta['raw_state'] or 'unknown'}")
    else:
        add("meta-block", False, "no `> RFC #N · 子议题 [NNN] · 状态：… · 依赖：…` block in the first 5 lines")
        if rfc is not None:
            add("rfc-match", False, "no meta block to compare against the expected RFC")
        add("number-match", False, "no meta block to read the [NNN] number from")
        effective = state
        add(
            "state-valid",
            effective in STATE_MACHINE,
            f"状态：{effective or 'unknown'}",
        )

    heads = heading_text(body)
    for name, label in SUB_LABELS:
        labels = label if isinstance(label, tuple) else (label,)
        add(f"label:{name}", any(any(p in h for p in labels) for h in heads), " / ".join(labels))

    violations = order_violations(heads, SUB_LABELS)
    add(
        "section-order",
        not violations,
        "sections follow the house order" if not violations else "; ".join(violations),
    )

    t = section(body.splitlines(), "任务清单")
    boxes = 0
    if t[0] is not None:
        boxes = len(re.findall(r"^\s*-\s*\[[ xX]\]", "\n".join(body.splitlines()[t[0] : t[1]]), re.M))
    add("task-checkbox", boxes >= 1, f"{boxes} checkbox lines under 任务清单")

    placeholders = body.count("待补充") + body.count("待拆解")
    rank = STATE_MACHINE.index(effective) if effective in STATE_MACHINE else 0
    gate = placeholders == 0 or rank == 0
    add("completeness-gate", gate, f"state={effective or 'unknown'} (rank {rank}), placeholders={placeholders}")

    if title is not None:
        ok = not TITLE_PREFIX.match(title)
        add(
            "title-convention",
            ok,
            f"title {title!r} "
            + (
                "carries a [NNN…] prefix; numbering belongs to the meta block and the tracking table only"
                if not ok
                else "has no [NNN] prefix"
            ),
        )

    return {
        "kind": "sub",
        "issue": issue,
        "state": effective,
        "placeholders": placeholders,
        "checks": checks,
        "ok": all(c["ok"] for c in checks),
    }


def check_main(body: str, issue=None) -> dict:
    checks = []

    def add(cid, ok, detail):
        checks.append({"id": cid, "ok": bool(ok), "detail": detail})

    lines = body.splitlines()
    heads = heading_text(body)
    for name, label in MAIN_LABELS:
        add(f"label:{name}", label in " ".join(heads), label)

    violations = order_violations(heads, MAIN_LABELS)
    add(
        "section-order",
        not violations,
        "sections follow the house order" if not violations else "; ".join(violations),
    )

    ms, me = section(lines, "元信息")
    meta_text = "\n".join(lines[ms:me]) if ms is not None else ""
    m = re.search(r"子议题[^\n]*?(\d+)\s*项", meta_text)
    add("count-line", m is not None, f"declared {m.group(1) if m else 'n/a'} 项 in 元信息")

    m = re.search(r"最后更新\s*[:：]\s*\d{4}-\d{2}-\d{2}", "\n".join(lines[:5]))
    add("last-updated", m is not None, "date present on the header line")

    add("state-machine", "规划" in body and "已关闭" in body and "状态机" in body,
        "state machine defined in the convention section")

    bad = 0
    for ln in lines:
        mrow = NUM_ROW.match(ln.strip())
        if mrow and not re.search(r"#\d+|issues/\d+", ln):
            bad += 1
    add("numbering-rows", bad == 0, f"{bad} [NNN] table row(s) without an issue reference")

    return {"kind": "main", "issue": issue, "checks": checks, "ok": all(c["ok"] for c in checks)}


def write_plan_md(args, report, edits) -> str:
    d = report["drift"]
    repo = args.repo or "local"
    apply_repo = args.repo or "<owner/name>"
    sec = d["missing_from_sections"]
    out = [
        f"# RFC #{args.issue} sync plan ({repo})",
        "",
        f"Generated {report['generated_at']} (UTC+8).",
        "",
        "Drift summary:",
        f"- Native sub-issues: {report['counts']['native']} "
        f"({report['counts']['native_open']} open / {report['counts']['native_closed']} closed); "
        f"in body: {report['counts']['in_body']}; "
        f"count line declares {report['counts']['declared']}; "
        f"expected {report['counts']['expected']}.",
        f"- Missing from body (body-wide): {d['missing_from_body'] or 'none'}.",
        "- Missing from mirror sections: "
        + "; ".join(f"{k} {v or 'none'}" for k, v in sec.items())
        + ".",
        f"- Unnumbered sub-issues: {d['unnumbered'] or 'none'} "
        f"(next free number: [{d['next_free_number']}]).",
        f"- Body-only issues (derived or closed, informational): "
        f"{report['body_only_issues'] or 'none'}.",
        f"- Shared numbers (informational): "
        f"{json.dumps(d['shared_numbers']) if d['shared_numbers'] else 'none'}.",
        f"- Status mismatches against live sub-issue state: "
        f"{len(d['status_mismatches'])}.",
        f"- Count line missing: {'yes' if d['count_line_missing'] else 'no'}.",
        "",
        "Planned edits:",
    ]
    if edits:
        for where, action, snippet in edits:
            out += [f"- **{where}** — {action}:"]
            out += [f"  `{snippet}`" if "\n" not in snippet else "  " + snippet.replace("\n", "\n  ")]
    elif d["status_mismatches"]:
        out.append("- none; only manual status follow-ups remain (see below).")
    else:
        out.append("- none; the body is already in sync.")
    if d["sections_not_found"]:
        out += ["", "Sections not found (no edits planned for them):", ""]
        out += [f"- {s}" for s in d["sections_not_found"]]
    out += [
        "",
        "Manual review before applying:",
        f"- The progress line in the task-list section is not auto-updated; live native "
        f"sub-issues are {report['counts']['native_open']} open / "
        f"{report['counts']['native_closed']} closed, so reword the open/closed counts.",
        "- Status and prerequisite cells carry placeholder values; fill them from the sub-issue meta block.",
        "- Status markers in the body may lag sub-issue state; refresh rows whose issue closed or changed state.",
    ]
    for item in d["status_mismatches"]:
        out.append(
            f"- #{item['issue']} ({item['state']}) in {item['where']}: "
            f"{item['problem']} — cell `{item['status_cell']}`."
        )
    if d["count_line_missing"]:
        out.append("- No count line found in the meta section; add one as `子议题 N 项`.")
    if d["unnumbered"]:
        new_numbers = [
            f"#{s['number']} -> [{s['assigned_number']}]"
            for s in report["native_sub_issues"]
            if s["number"] in d["unnumbered"]
        ]
        out.append(
            "- Newly assigned numbers for unnumbered sub-issues: "
            + ", ".join(new_numbers)
            + "."
        )
    out += [
        "",
        "Apply after review:",
        "",
        "```bash",
        f"gh issue edit {args.issue} --repo {apply_repo} --body-file <patched-body-file>",
        "```",
        "",
    ]
    return "\n".join(out)


def rfc_issue_numbers(body: str) -> dict:
    """Map native issue number -> [NNN] using the RFC tracking/numbering tables."""
    lines = body.splitlines()
    mapping = {}
    for label in (
        SYNC_LABEL_DEFAULTS["track_label"],
        SYNC_LABEL_DEFAULTS["numbering_label"],
    ):
        s, e = section(lines, label)
        if s is None:
            continue
        for ln in lines[s : min(e, len(lines))]:
            m = NUM_ROW.match(ln.strip())
            if m:
                issue_no = int(m.group(2))
                mapping.setdefault(issue_no, m.group(1))
    return mapping


def add_common(p: argparse.ArgumentParser) -> None:
    p.add_argument("--repo", help="owner/name, e.g. acme/console (required for live reads)")
    p.add_argument("--issue", type=int, required=True, help="RFC umbrella issue number")
    p.add_argument(
        "--meta-label",
        default=SYNC_LABEL_DEFAULTS["meta_label"],
        help="heading label of the meta section",
    )
    p.add_argument(
        "--count-line",
        default=SYNC_LABEL_DEFAULTS["count_line"],
        help="row label holding the count",
    )
    p.add_argument(
        "--count-unit",
        default=SYNC_LABEL_DEFAULTS["count_unit"],
        help="unit after the count, e.g. 项 or items",
    )
    p.add_argument(
        "--map-label",
        default=SYNC_LABEL_DEFAULTS["map_label"],
        help="heading label of the capability map",
    )
    p.add_argument(
        "--track-label",
        default=SYNC_LABEL_DEFAULTS["track_label"],
        help="heading label of the tracking table",
    )
    p.add_argument(
        "--tasks-label",
        default=SYNC_LABEL_DEFAULTS["tasks_label"],
        help="heading label of the task-list section",
    )
    p.add_argument(
        "--numbering-label",
        default=SYNC_LABEL_DEFAULTS["numbering_label"],
        help="heading label of the numbering table",
    )
    p.add_argument(
        "--updated-line",
        default=SYNC_LABEL_DEFAULTS["updated_line"],
        help="label of the last-updated line",
    )
    p.add_argument(
        "--progress-label",
        default=SYNC_LABEL_DEFAULTS["progress_label"],
        help="label of the tickable progress line",
    )
    p.add_argument(
        "--status-label",
        default=SYNC_LABEL_DEFAULTS["status_label"],
        help="table column header holding the status cell",
    )
    p.add_argument("--body-file", help="local RFC body file instead of fetching it")
    p.add_argument("--sub-issues-file", help="local JSON sub-issue list instead of the API")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(
        prog="rfc_subissue_sync.py",
        description="Audit and render RFC body mirror-section sync against native sub-issues.",
    )
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("audit", help="report drift as JSON")
    r = sub.add_parser("render", help="write a patched body + sync plan locally")
    for sp in (a, r):
        add_common(sp)
    a.add_argument("--report-out", help="write the JSON report to this file")
    a.add_argument("--pretty", action="store_true", help="indent the stdout JSON")
    r.add_argument("--out", help="write the patched body to this file")
    r.add_argument("--plan-out", help="write the sync plan (markdown) to this file")
    r.add_argument("--report-out", help="write the JSON report to this file")
    r.add_argument("--status-cell", default="⚪ 规划中", help="status cell for new rows")

    d = sub.add_parser("draft", help="emit a convention-valid issue body skeleton")
    d.add_argument("--kind", choices=["main", "sub"], required=True)
    d.add_argument("--title", help="issue title (H1 / short capability name)")
    d.add_argument("--rfc", type=int, help="RFC umbrella issue number (required for sub)")
    d.add_argument("--repo", help="owner/name, used for self-reference links in the main draft")
    d.add_argument("--number", help="sub-issue [NNN]; take the next free number from `audit`")
    d.add_argument("--dep", default="无", help="dependency value in the meta block")
    d.add_argument("--status", default="⚪ 规划", help="initial status")
    d.add_argument("--out", help="write the body to this file instead of stdout")

    c = sub.add_parser("check", help="validate an issue body against the convention contract")
    c.add_argument("--kind", choices=["main", "sub"], required=True)
    c.add_argument("--repo", help="owner/name for a live check")
    c.add_argument("--issue", type=int, help="issue number for a live check (RFC number for --all-subs)")
    c.add_argument("--body-file", help="validate a local body file instead of fetching")
    c.add_argument("--all-subs", action="store_true", help="live-check every native sub-issue of the RFC")
    c.add_argument("--state", help="override the parsed state for the completeness gate")
    c.add_argument("--number", help="expected [NNN] in the meta block")
    c.add_argument("--rfc", type=int, help="expected RFC number in the meta block")
    c.add_argument("--title", help="issue title for the title-convention check")
    c.add_argument("--report-out", help="write the JSON report to this file")
    c.add_argument("--pretty", action="store_true", help="indent the JSON")
    args = p.parse_args(argv)

    if args.cmd == "draft":
        text = draft_main(args) if args.kind == "main" else draft_sub(args)
        if args.out:
            Path(args.out).write_text(text, encoding="utf-8")
            print(f"draft: {args.out}", file=sys.stderr)
        else:
            sys.stdout.write(text)
        return 0

    if args.cmd == "check":
        reports = []
        if args.all_subs:
            if args.kind != "sub":
                fail("--all-subs is only valid with --kind sub")
            if not (args.repo and args.issue):
                fail("--all-subs requires --repo and --issue (the RFC umbrella number)")
            rfc_body = gh_json(f"repos/{args.repo}/issues/{args.issue}")["body"]
            numbers = rfc_issue_numbers(rfc_body)
            raw = gh_paginated(f"repos/{args.repo}/issues/{args.issue}/sub_issues")
            for s in sorted(raw, key=lambda x: x["number"]):
                issue_no = int(s["number"])
                issue_obj = gh_json(f"repos/{args.repo}/issues/{issue_no}")
                body = issue_obj.get("body") or ""
                reports.append(
                    check_sub(
                        body,
                        title=issue_obj.get("title") or s.get("title"),
                        number=numbers.get(issue_no),
                        issue=issue_no,
                        rfc=args.issue,
                    )
                )
            combined = {
                "generated_at": now_stamp(),
                "repo": args.repo,
                "rfc": args.issue,
                "issues": {str(r["issue"]): r for r in reports},
                "summary": {
                    "pass": [r["issue"] for r in reports if r["ok"]],
                    "fail": [r["issue"] for r in reports if not r["ok"]],
                },
            }
            text = json.dumps(combined, ensure_ascii=False, sort_keys=True, indent=2 if args.pretty else None)
        else:
            if args.body_file:
                body = Path(args.body_file).read_text(encoding="utf-8")
                title, issue = args.title, args.issue
            else:
                if not (args.repo and args.issue):
                    fail("check requires --body-file or --repo + --issue")
                meta = gh_json(f"repos/{args.repo}/issues/{args.issue}")
                body, title, issue = meta["body"], args.title or meta.get("title"), args.issue
            if args.kind == "main":
                r_ = check_main(body, issue)
            else:
                r_ = check_sub(
                    body,
                    title=title,
                    number=args.number,
                    state=args.state,
                    issue=issue,
                    rfc=args.rfc,
                )
            reports = [r_]
            text = json.dumps(r_, ensure_ascii=False, sort_keys=True, indent=2 if args.pretty else None)
        if args.report_out:
            Path(args.report_out).write_text(text + "\n", encoding="utf-8")
            print(f"report: {args.report_out}", file=sys.stderr)
        else:
            print(text)
        failed = [r for r in reports if not r.get("ok")]
        print(f"checks: {len(reports)} report(s), {len(failed)} failing", file=sys.stderr)
        return 1 if failed else 0

    if not args.repo and not (args.body_file and args.sub_issues_file):
        fail(
            f"{args.cmd} requires --repo for live reads, or both --body-file and "
            "--sub-issues-file for an offline rehearsal"
        )

    body, subs = fetch(args.repo, args.issue, args)
    plan = analyze(args, body, subs)
    report = build_report(args, plan)
    drift = report["drift"]

    if args.cmd == "audit":
        text = json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2 if args.pretty else None)
        if args.report_out:
            Path(args.report_out).write_text(text + "\n", encoding="utf-8")
            print(f"report: {args.report_out}")
        else:
            print(text)
        sec_missing = {
            k: v for k, v in drift["missing_from_sections"].items() if v
        }
        print(
            f"drift: missing={drift['missing_from_body']} sections={sec_missing or 'none'} "
            f"unnumbered={drift['unnumbered']} "
            f"status_mismatches={len(drift['status_mismatches'])} "
            f"count {report['counts']['declared']} -> {report['counts']['expected']}",
            file=sys.stderr,
        )
        return 1 if drift["present"] else 0

    if plan["sections_missing"]:
        fail(
            f"{args.cmd}: mirror sections not found: "
            + ", ".join(plan["sections_missing"])
            + "; pass matching --*-label flags or inspect `audit` first"
        )
    patched, edits = render(args, plan)
    if args.out:
        Path(args.out).write_text(patched, encoding="utf-8")
    plan_md = write_plan_md(args, report, edits)
    if args.plan_out:
        Path(args.plan_out).write_text(plan_md, encoding="utf-8")
    if args.report_out:
        Path(args.report_out).write_text(
            json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
            encoding="utf-8",
        )
    print(
        f"edits: {len(edits)} | patched body: {args.out or '<stdout>'} | plan: {args.plan_out or '<not written>'}",
        file=sys.stderr,
    )
    if not args.out:
        sys.stdout.write(patched)
    return 0


if __name__ == "__main__":
    sys.exit(main())
