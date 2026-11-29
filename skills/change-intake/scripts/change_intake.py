#!/usr/bin/env python3
"""change-intake: route a proposed change into GitHub issues or a local plan.

A local `changes/` directory is the only state. One record per proposed change
holds the routing decision, the breakdown and the hand-off to the real tracker
(issue numbers on GitHub, a plan-flow `NN` locally). The script enforces the
routing gates. `publish` creates the GitHub issues through `gh` and writes the
real numbers back; the script never modifies `plans/` itself.

Standard library only. All timestamps are UTC+8 (`YYYY-MM-DD HH:mm:ss`).
"""

from __future__ import annotations

import argparse
import functools
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

KINDS = ("feature", "fix")
MODES = ("github", "local")
ROOT_MARKER = "changes/README.md"
WRITE_PERMS = ("triage", "push", "maintain", "admin")


class IntakeError(Exception):
    """A user-facing failure; printed without a traceback."""


def now() -> str:
    return datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d %H:%M:%S")


# --------------------------------------------------------------------------- #
# GitHub probe (pure decision + thin process wrappers)
# --------------------------------------------------------------------------- #


def parse_github_remote(url: str) -> str:
    """`git@github.com:o/r.git`, `https://github.com/o/r` -> `o/r`; else ""."""
    value = re.sub(r"\.git$", "", url.strip().rstrip("/"))
    match = re.search(r"github\.com[:/]([^/]+)/([^/]+)$", value)
    if not match:
        return ""
    owner, name = match.groups()
    if not re.fullmatch(r"[\w.-]+", owner) or not re.fullmatch(r"[\w.-]+", name):
        return ""
    return f"{owner}/{name}"


def sanitize_remote(url: str) -> str:
    """Never print credentials embedded in an HTTPS remote URL."""
    return re.sub(r"(://)[^/@\s]+@", r"\1<redacted>@", url)


def decide(checks: dict) -> tuple[str, str]:
    """The whole routing policy. Kept pure so it can be tested offline."""
    if not checks["github_url"]:
        return "local", "origin is not a GitHub repository"
    if not checks["gh_cli"]:
        return "local", "gh CLI is not installed"
    if not checks["gh_auth"]:
        return "local", "gh is not authenticated"
    if not checks["repo_slug"]:
        return "local", "cannot resolve owner/name"
    if not checks["issue_write"]:
        return "local", "no issue write permission on this repository"
    return "github", f"{checks['repo_slug']} accepts issues"


def run(cmd: list[str], cwd: Path | None = None) -> str:
    if not shutil.which(cmd[0]):
        return ""
    try:
        result = subprocess.run(
            cmd,
            cwd=str(cwd) if cwd else None,
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    return result.stdout.strip() if result.returncode == 0 else ""


def probe_checks(cwd: Path | None = None) -> dict:
    remote = run(["git", "remote", "get-url", "origin"], cwd)
    from_remote = parse_github_remote(remote)
    gh_cli = bool(shutil.which("gh"))
    gh_auth = False
    slug = ""
    if gh_cli:
        auth = subprocess.run(
            ["gh", "auth", "status"],
            cwd=str(cwd) if cwd else None,
            capture_output=True,
            check=False,
        )
        gh_auth = auth.returncode == 0
    issue_write = False
    if gh_cli and gh_auth:
        slug = run(["gh", "repo", "view", "--json", "nameWithOwner", "-q", ".nameWithOwner"], cwd)
        slug = parse_github_remote(f"https://github.com/{slug}") if slug else from_remote
        if slug:
            raw = run(["gh", "api", f"repos/{slug}", "--jq", ".permissions"], cwd)
            try:
                perms = json.loads(raw) if raw else {}
            except ValueError:
                perms = {}
            issue_write = any(perms.get(key) is True for key in WRITE_PERMS)
    return {
        "remote": sanitize_remote(remote),
        "github_url": bool(from_remote),
        "gh_cli": gh_cli,
        "gh_auth": gh_auth,
        "repo_slug": slug,
        "issue_write": issue_write,
    }


def probe(cwd: Path | None = None) -> dict:
    checks = probe_checks(cwd)
    mode, reason = decide(checks)
    return {"mode": mode, "reason": reason, "repo": checks["repo_slug"], "checks": checks}


# --------------------------------------------------------------------------- #
# Root and record model
# --------------------------------------------------------------------------- #


def find_root(explicit: str | None) -> Path:
    """Resolve the `changes/` directory. `--root` names the repository root."""
    candidate = explicit or os.environ.get("CHANGE_INTAKE_ROOT")
    if candidate:
        base = Path(candidate).expanduser().resolve()
        if (base / "changes" / "README.md").is_file():
            return base / "changes"
        if base.name == "changes" and (base / "README.md").is_file():
            return base
        raise IntakeError(f"no changes/ directory under {base}; run `init` first")
    here = Path.cwd().resolve()
    for directory in (here, *here.parents):
        if (directory / ROOT_MARKER).is_file():
            return directory / "changes"
    raise IntakeError("no changes/ directory found; run `init` or pass --root")


class Record:
    def __init__(self, path: Path):
        self.path = path
        self.lines = path.read_text(encoding="utf-8").split("\n")

    def meta(self) -> dict[str, str]:
        end = self._frontmatter_end()
        out: dict[str, str] = {}
        for line in self.lines[1:end] if end > 0 else []:
            key, sep, value = line.partition(":")
            if sep:
                value = value.strip()
                if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
                    value = value[1:-1]
                out[key.strip()] = value
        return out

    def _frontmatter_end(self) -> int:
        if self.lines and self.lines[0] == "---":
            for index in range(1, len(self.lines)):
                if self.lines[index] == "---":
                    return index
        return -1

    def set_meta(self, key: str, value: str) -> None:
        end = self._frontmatter_end()
        if end < 0:
            raise IntakeError(f"{self.path.name}: missing frontmatter")
        for index in range(1, end):
            if self.lines[index].partition(":")[0].strip() == key:
                self.lines[index] = f"{key}: {value}"
                return
        self.lines.insert(end, f"{key}: {value}")

    def append_to_section(self, heading: str, line: str) -> None:
        start = next((i for i, text in enumerate(self.lines) if text.strip() == heading), -1)
        if start < 0:
            while self.lines and self.lines[-1] == "":
                self.lines.pop()
            self.lines += ["", heading, "", line, ""]
            return
        end = next(
            (i for i in range(start + 1, len(self.lines)) if self.lines[i].startswith("## ")),
            len(self.lines),
        )
        insert_at = end
        while insert_at > start + 1 and self.lines[insert_at - 1].strip() == "":
            insert_at -= 1
        self.lines.insert(insert_at, line)

    def replace_section(self, heading: str, lines: list[str]) -> None:
        start = next((i for i, text in enumerate(self.lines) if text.strip() == heading), -1)
        if start < 0:
            self.lines += ["", heading, "", *lines, ""]
            return
        end = next(
            (i for i in range(start + 1, len(self.lines)) if self.lines[i].startswith("## ")),
            len(self.lines),
        )
        self.lines[start + 1 : end] = ["", *lines, ""]

    def log(self, message: str) -> None:
        self.append_to_section("## 进度日志", f"- {now()} {message}")

    def save(self) -> None:
        self.set_meta("updated", now())
        self.path.write_text("\n".join(self.lines) + "\n", encoding="utf-8")


def all_records(root: Path) -> list[Record]:
    return [Record(path) for path in sorted(root.glob("[0-9][0-9][0-9]-*.md"))]


def resolve(root: Path, ref: str) -> Record:
    records = all_records(root)
    wanted = ref.lower().removesuffix(".md")
    exact = [r for r in records if r.path.stem.lower() == wanted]
    if not exact and wanted.isdigit():
        exact = [r for r in records if r.path.stem.split("-")[0] == f"{int(wanted):03d}"]
    hits = exact or [r for r in records if wanted in r.path.stem.lower()]
    if not hits:
        raise IntakeError(f"no change record matches '{ref}'")
    if len(hits) > 1:
        names = ", ".join(r.path.name for r in hits)
        raise IntakeError(f"'{ref}' is ambiguous: {names}")
    return hits[0]


def next_number(root: Path) -> int:
    numbers = [int(m.group(1)) for p in root.glob("[0-9][0-9][0-9]-*.md") if (m := re.match(r"(\d+)-", p.name))]
    return max(numbers, default=0) + 1


PLANS_CONTRACT = """# Plans

This is the minimum `plans/README.md` plan centre required by the plan-flow
skill. plan-flow's own `SKILL.md` is the authority for the contract; this file
is generated by change-intake so a repository without one can still be planned
locally.

| State | Directory | Meaning |
| --- | --- | --- |
| planing | `planing/` | Designed and broken down; ready to implement |
| pending | `pending/` | Blocked on a product, security, release or platform decision |
| archive | `archive/` | Done; read-only except for corrections |

## Priorities

- **P0** — boundary escape, credential leak, wrong-workspace write or uncontrolled damage
- **P1** — unreachable core features, incomplete recovery, unreliable concurrent writes or broken gates
- **P2** — everything else

## Definition of Done

Every plan keeps these five items under `## 完成标准`:

1. `code` — implementation, migration and docs complete, no dual-track logic
2. `linter_result` — lint exits 0, with command and exit code recorded
3. `unit_test_result` — new boundary tests pass, with evidence
4. `func_test_result` — real-process verification of the scenario
5. `status` — state, remaining risks and rollback recorded

## Rules

- The directory is the state; checkboxes in the file are the progress.
- Use `plan_flow.py move` to change state; never hand-move plan files.
- Archive refuses open checkboxes, missing DoD keys and `待补充` / `待拆解` placeholders.
- All timestamps are UTC+8, `YYYY-MM-DD HH:mm:ss`.
"""


def ensure_plans_contract(repo_root: Path) -> bool:
    """Create a minimal plans/README.md if absent; never overwrite one."""
    target = repo_root / "plans" / "README.md"
    if target.is_file():
        return False
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(PLANS_CONTRACT, encoding="utf-8")
    return True


init_readme = """# Change intake

This directory is the single source of truth for routed changes. One file per
proposal: `NNN-<slug>.md`. The file records the routing decision, the breakdown
and the hand-off to the real tracker — issue numbers on GitHub, a plan-flow
`NN` locally. Nothing here is a second copy of an issue or a plan.

| Field | Meaning |
| --- | --- |
| `mode: github` | `main` plus optional `children` issue numbers must be bound |
| `mode: local` | `plan` must be bound to a plan-flow plan |

`skills/change-intake/scripts/change_intake.py check --strict` exits non-zero
while any record is unbound or has a binding that contradicts its mode. All
timestamps are UTC+8, `YYYY-MM-DD HH:mm:ss`.
"""


# --------------------------------------------------------------------------- #
# GitHub publishing (injectable `gh` so the whole flow is testable offline)
# --------------------------------------------------------------------------- #

LABEL_SPECS = {
    "rfc": ("1d76db", "Design proposal tracked by change-intake"),
    "task-pool": ("0e8a16", "Pool of fix records tracked by change-intake"),
    "change-intake": ("fbca04", "Created by the change-intake skill"),
    "fix": ("d93f0b", "Fix record tracked by change-intake"),
}
SUBISSUE_MUTATION = (
    "mutation($issueId:ID!,$subIssueId:ID!){"
    "addSubIssue(input:{issueId:$issueId,subIssueId:$subIssueId})"
    "{issue{number}subIssue{number}}}"
)


def real_gh(args: list[str], cwd: Path | None = None) -> str:
    """Run one gh command; fail loudly so no issue number is ever fabricated."""
    if not shutil.which("gh"):
        raise IntakeError("gh CLI is not installed")
    try:
        result = subprocess.run(
            ["gh", *args],
            cwd=str(cwd) if cwd else None,
            capture_output=True,
            text=True,
            check=False,
            timeout=60,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise IntakeError(f"gh {' '.join(args[:3])} failed: {exc}") from exc
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip().splitlines()
        raise IntakeError(
            f"gh {' '.join(args[:3])} failed: {detail[-1] if detail else 'unknown error'}"
        )
    return result.stdout.strip()


def breakdown_tasks(record: Record) -> list[str]:
    tasks: list[str] = []
    in_section = False
    for line in record.lines:
        if line.startswith("## "):
            in_section = line.strip() == "## 拆解"
            continue
        if in_section and re.match(r"^- \[[ xX]\] ", line):
            tasks.append(line[6:].strip())
    return tasks


def section_text(record: Record, heading: str) -> str:
    start = next((i for i, line in enumerate(record.lines) if line.strip() == heading), -1)
    if start < 0:
        return ""
    end = next(
        (i for i in range(start + 1, len(record.lines)) if record.lines[i].startswith("## ")),
        len(record.lines),
    )
    return "\n".join(line for line in record.lines[start + 1 : end] if line.strip()).strip()


def risk_text(record: Record) -> str:
    """Risk lives in a dedicated section, or in the generated `## 拆解` line."""
    section = section_text(record, "## 风险与回滚")
    if section:
        return section
    for line in record.lines:
        if line.strip().startswith("- 风险与回滚："):
            value = line.split("：", 1)[1].strip()
            if value and value != "待补充":
                return value
    return "待补充"


def issue_number(output: str) -> str:
    match = re.search(r"/issues/(\d+)", output)
    if not match:
        raise IntakeError(f"cannot read an issue number from gh output: {output!r}")
    return match.group(1)


def issue_number_arg(value: str) -> str:
    """Validate a user-supplied issue number before writing it to a record."""
    if not value.isdigit():
        raise IntakeError(f"invalid issue number: {value}")
    return str(int(value))


def tasks_fingerprint(tasks: list[str]) -> str:
    """Legacy identity of the breakdown, kept so old records can migrate."""
    return hashlib.sha256("\n".join(tasks).encode("utf-8")).hexdigest()[:12]


def identity_fingerprint(title: str, kind: str, tasks: list[str]) -> str:
    """Identity of the published issues: title, kind and breakdown."""
    payload = "\n".join([title, kind, *tasks])
    return "v2:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()[:12]


def find_remote_issue(gh, repo: str, title: str, marker: str = "") -> str:
    """Recover an issue whose number was not saved before an interruption.

    The marker (source record for a main issue, parent reference for a child)
    prevents adopting an unrelated issue that happens to share the title.
    """
    raw = gh(
        ["issue", "list", "--repo", repo, "--state", "all", "--limit", "100",
         "--json", "number,title,body"]
    )
    try:
        issues = json.loads(raw) if raw else []
    except ValueError:
        return ""
    for issue in issues:
        if issue.get("title") != title:
            continue
        if marker and marker not in (issue.get("body") or ""):
            continue
        return str(issue["number"])
    return ""


def main_body(record: Record, tasks: list[str], children: list[str]) -> str:
    label = "RFC" if record.meta().get("kind") == "feature" else "Task Pool"
    lines = [
        f"{label} generated from `changes/{record.path.name}`.",
        "",
        "## 目标",
        "",
        section_text(record, "## 目标") or "待补充",
        "",
        "## 任务",
        "",
    ]
    for index, task in enumerate(tasks):
        ref = f"#{children[index]}" if index < len(children) else "待创建"
        lines.append(f"- [ ] {ref} — {task}")
    lines += ["", "## 风险与回滚", "", risk_text(record), ""]
    return "\n".join(lines)


def mapping_lines(main: str, children: list[str], label: str) -> list[str]:
    return [
        f"- 主 issue：#{main}（{label}）",
        f"- 子 issue：{', '.join('#' + c for c in children) if children else '待创建'}",
        "- 本地计划：不适用",
    ]


def preview_gh(repo: str):
    """Dry-run gh: print every command, return shaped fake responses."""
    counter = {"n": 100}

    def preview(args: list[str]) -> str:
        print("gh " + " ".join(shlex.quote(arg) for arg in args))
        if args[:2] == ["issue", "create"]:
            counter["n"] += 1
            return f"https://github.com/{repo}/issues/{counter['n']}"
        if args[:2] == ["api", "graphql"]:
            return "101"
        if args[0] == "api" and "--jq" in args:
            return "NODE_dry_run"
        return ""

    return preview


def link_subissue(gh, repo: str, main: str, child: str) -> bool:
    """Attach child under main. GraphQL is the working path; REST is a fallback."""
    parent_node = gh(["api", f"repos/{repo}/issues/{main}", "--jq", ".node_id"])
    child_node = gh(["api", f"repos/{repo}/issues/{child}", "--jq", ".node_id"])
    if parent_node and child_node:
        try:
            result = gh(
                ["api", "graphql", "-f", f"query={SUBISSUE_MUTATION}",
                 "-f", f"issueId={parent_node}", "-f", f"subIssueId={child_node}",
                 "--jq", ".data.addSubIssue.issue.number"]
            )
            if result.strip().isdigit():
                return True
        except IntakeError:
            pass
    # REST wants the numeric issue id, not the issue number used by GraphQL's
    # node_id lookup above. Fetching it only on fallback keeps the happy path
    # to two API calls.
    try:
        child_id = gh(["api", f"repos/{repo}/issues/{child}", "--jq", ".id"])
        if not child_id.strip().isdigit():
            return False
        gh(
            ["api", "-X", "POST", f"repos/{repo}/issues/{main}/sub_issues",
             "-F", f"sub_issue_id={child_id}"]
        )
        return True
    except IntakeError:
        return False


def publish_record(
    record: Record, gh=None, dry_run: bool = False, cwd: Path | None = None
) -> dict:
    """Create or resume the issues for one routed change; bind real numbers.

    Re-running is safe while the breakdown is unchanged: an existing main issue
    is reused and only missing children are created. Each creation is saved
    immediately. A changed breakdown is refused instead of being mapped by list
    position, which would duplicate issues and scramble the checklist.
    """
    meta = record.meta()
    if meta.get("mode") != "github":
        raise IntakeError(f"{record.path.name} is a local record; publish needs mode=github")
    repo = meta.get("repo", "-")
    if not repo or repo == "-":
        raise IntakeError(f"{record.path.name} has no repository to publish to")

    working = record
    if dry_run:
        gh = preview_gh(repo)
        working = Record.__new__(Record)
        working.path = record.path
        working.lines = list(record.lines)
    elif gh is None:
        gh = functools.partial(real_gh, cwd=cwd)

    tasks = breakdown_tasks(working)
    if not tasks:
        raise IntakeError(f"{record.path.name} has no tasks to publish")
    title = working.meta().get("title", "")
    kind = working.meta().get("kind", "")
    fingerprint = identity_fingerprint(title, kind, tasks)
    recorded = working.meta().get("tasks_sha", "")
    # Records from before v2 stored a bare hash of tasks; migrate them once.
    if recorded and recorded != fingerprint and recorded != tasks_fingerprint(tasks):
        raise IntakeError(
            f"{record.path.name}: title, kind or breakdown changed since publish "
            f"(recorded {recorded}, now {fingerprint}); reconcile issue numbers "
            "by hand instead of re-running publish"
        )
    if recorded != fingerprint:
        working.set_meta("tasks_sha", fingerprint)
        # Persist the upgrade even when this run creates nothing new.
        if not dry_run:
            working.save()
    main = working.meta().get("main", "")
    children = [c.strip() for c in working.meta().get("children", "").split(",") if c.strip()]
    label = "RFC" if kind == "feature" else "Task Pool"
    labels = "rfc,change-intake" if kind == "feature" else "task-pool,change-intake"

    existing = set(gh(["label", "list", "--json", "name", "-q", ".[].name"]).splitlines())
    for name, (color, description) in LABEL_SPECS.items():
        if name not in existing:
            gh(["label", "create", name, "--color", color, "--description", description])

    if not main:
        recovered = find_remote_issue(
            gh, repo, f"{label}: {working.meta().get('title', '')}",
            f"changes/{record.path.name}",
        )
        if recovered:
            main = recovered
            working.set_meta("main", main)
            working.replace_section("## 远端映射", mapping_lines(main, children, label))
            working.log(f"publish: recovered {label} #{main} from remote")
            if not dry_run:
                working.save()
            print(f"recovered {label} #{main} from remote")
        else:
            url = gh(
                [
                    "issue", "create",
                    "--title", f"{label}: {working.meta().get('title', '')}",
                    "--label", labels,
                    "--body", main_body(working, tasks, []),
                ]
            )
            main = issue_number(url)
            working.set_meta("main", main)
            working.replace_section("## 远端映射", mapping_lines(main, children, label))
            working.log(f"publish: created {label} #{main}")
            if not dry_run:
                working.save()
            print(f"created {label} #{main}")
    else:
        print(f"reusing {label} #{main}")

    created_children = 0
    for index in range(len(children), len(tasks)):
        task = tasks[index]
        body = f"- 主 issue：#{main}\n- 任务：{task}\n- 验收：完成本条任务后关闭该 issue。"
        child = find_remote_issue(gh, repo, task, f"#{main}") if main else ""
        if child:
            action = "recovered"
        else:
            child_url = gh(
                [
                    "issue", "create",
                    "--title", task,
                    "--label", "change-intake,fix",
                    "--body", body,
                ]
            )
            child = issue_number(child_url)
            if not link_subissue(gh, repo, main, child):
                print(f"warning: native sub-issue link failed for #{child}; checklist kept")
            created_children += 1
            action = "created"
        children.append(child)
        working.set_meta("children", ", ".join(children))
        working.replace_section("## 远端映射", mapping_lines(main, children, label))
        working.log(f"publish: {action} child #{child} — {task}")
        if not dry_run:
            working.save()
        print(f"  {action} child #{child}: {task}")

    # Only rewrite the remote body when children actually changed, so a plain
    # re-run does not wipe checkbox ticks or notes a human added to the issue.
    if created_children:
        gh(["issue", "edit", main, "--body", main_body(working, tasks, children)])
        if not dry_run:
            working.log(f"publish: linked {len(children)} child issue(s) to #{main}")
            working.save()
    return {"main": main, "children": children, "created": created_children}


# --------------------------------------------------------------------------- #
# Commands
# --------------------------------------------------------------------------- #


def cmd_init(args: argparse.Namespace) -> None:
    root = Path(args.root).expanduser().resolve() if args.root else Path.cwd().resolve()
    marker = root / ROOT_MARKER
    marker.parent.mkdir(parents=True, exist_ok=True)
    if marker.exists():
        print(f"already initialized: {marker}")
        return
    marker.write_text(init_readme, encoding="utf-8")
    print(f"initialized {marker}")


def cmd_init_plans(args: argparse.Namespace) -> None:
    base = Path(args.root).expanduser().resolve() if args.root else Path.cwd().resolve()
    target = base / "plans" / "README.md"
    if ensure_plans_contract(base):
        print(f"initialized {target}")
    else:
        print(f"already present: {target}")


def cmd_probe(args: argparse.Namespace) -> None:
    result = probe(Path(args.cwd).expanduser().resolve() if args.cwd else None)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return
    print(f"mode={result['mode']} repo={result['repo'] or '-'} reason={result['reason']}")
    for key, value in result["checks"].items():
        print(f"  {key}: {value}")


def cmd_new(args: argparse.Namespace) -> None:
    root = find_root(args.root)
    result = probe(Path(args.cwd).expanduser().resolve() if args.cwd else None)
    mode = args.mode or result["mode"]
    if mode not in MODES:
        raise IntakeError(f"invalid mode: {mode}")
    repo = (args.repo or result["repo"]) if mode == "github" else ""
    if mode == "github" and not repo:
        raise IntakeError("--repo is required when routing to GitHub without a detected remote")
    if args.kind not in KINDS:
        raise IntakeError(f"invalid --kind: {args.kind}")
    if not args.task:
        raise IntakeError("at least one --task is required; a change with no steps needs no record")

    title = args.title.strip()
    # A title is injected into YAML frontmatter; a newline could forge fields.
    if any(char in title for char in "\r\n"):
        raise IntakeError("title must be a single line")
    for record in all_records(root):
        existing = record.meta().get("title", "").strip().lower()
        if existing == title.lower():
            raise IntakeError(f"already routed as {record.path.name}; resume it instead of duplicating")

    slug = args.slug or re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    if not slug:
        raise IntakeError("title has no ASCII characters; pass --slug")
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug):
        raise IntakeError("--slug must be lowercase letters/digits separated by single hyphens")
    number = next_number(root)
    target = root / f"{number:03d}-{slug}.md"
    stamp = now()
    kind_label = "RFC" if args.kind == "feature" else "Task Pool"
    probe_note = (
        f"手动指定（探测结果为 {result['mode']}：{result['reason']}）"
        if args.mode and args.mode != result["mode"]
        else result["reason"]
    )
    decision = (
        f"- 模式：github（仓库 {repo}；{probe_note}）"
        if mode == "github"
        else f"- 模式：local（{probe_note}；交给 plan-flow）"
    )
    lines = [
        "---",
        f"id: {number:03d}",
        f"title: {title}",
        f"kind: {args.kind}",
        f"mode: {mode}",
        f"repo: {repo or '-'}",
        'main: ""',
        'children: ""',
        'plan: ""',
        'tasks_sha: ""',
        f"created: {stamp}",
        f"updated: {stamp}",
        "---",
        "",
        f"# {title}",
        "",
        "## 决策",
        "",
        decision,
        f"- 类型：{args.kind} → {kind_label} 主 issue + 子 issue"
        if mode == "github"
        else f"- 类型：{args.kind} → 本地计划（plan-flow）",
        "",
        "## 目标",
        "",
        args.goal or "待补充：一句话描述完成后的可观察结果。",
        "",
        "## 拆解",
        "",
        f"### {kind_label}: {title}（主）",
        "",
        "- 包含：待补充",
        "- 不包含：待补充",
        "",
    ]
    for task in args.task:
        lines.append(f"- [ ] {task}")
    lines += [
        "",
        "- 风险与回滚：待补充",
        "",
        "## 远端映射",
        "",
        "- 主 issue：待创建",
        "- 子 issue：待创建",
        "- 本地计划：待创建",
        "",
        "## 进度日志",
        "",
        f"- {stamp} 创建路由记录（mode={mode}, kind={args.kind}）",
        "",
    ]
    target.write_text("\n".join(lines), encoding="utf-8")
    print(f"created {target.relative_to(root)}  mode={mode} kind={args.kind}")
    if mode == "github":
        print("next: create the issues and bind their real numbers in one step:")
        print(f"  change_intake.py publish {number:03d}")
    else:
        if ensure_plans_contract(root.parent):
            print(f"created {root.parent / 'plans' / 'README.md'} (plan-flow contract)")
        print("next: load the plan-flow skill, create its plan, then:")
        print(f"  change_intake.py bind {number:03d} --plan NN")


def cmd_bind(args: argparse.Namespace) -> None:
    root = find_root(args.root)
    record = resolve(root, args.ref)
    meta = record.meta()
    mode = meta.get("mode", "")
    if args.plan and mode != "local":
        raise IntakeError(f"{record.path.name} is a github record; --plan is not allowed")
    if (args.main or args.child) and mode != "github":
        raise IntakeError(f"{record.path.name} is a local record; use --plan instead")
    if mode == "local":
        if not args.plan:
            raise IntakeError("--plan is required for a local record")
        record.set_meta("plan", args.plan)
        mapping = [f"- 本地计划：plans/planing/{args.plan}-*.md"]
    else:
        if not args.main:
            raise IntakeError("--main is required for a github record")
        children = (
            [issue_number_arg(value) for value in args.child]
            if args.child
            else [c.strip() for c in meta.get("children", "").split(",") if c.strip()]
        )
        record.set_meta("main", issue_number_arg(args.main))
        record.set_meta("children", ", ".join(children))
        kind = meta.get("kind", "")
        label = "RFC" if kind == "feature" else "Task Pool"
        mapping = [
            f"- 主 issue：#{args.main}（{label}）",
            f"- 子 issue：{', '.join('#' + c for c in children) if children else '无'}",
            "- 本地计划：不适用",
        ]
    record.replace_section("## 远端映射", mapping)
    record.log(args.note or f"绑定远端映射（mode={mode}）")
    record.save()
    print(f"bound {record.path.name}: {'; '.join(mapping)}")


def cmd_publish(args: argparse.Namespace) -> None:
    root = find_root(args.root)
    # gh resolves the target repo from its working directory, so --cwd (or the
    # repository root implied by --root) must drive both the probe and gh.
    cwd = Path(args.cwd).expanduser().resolve() if args.cwd else root.parent
    record = resolve(root, args.ref)
    detected = probe(cwd)
    repo = record.meta().get("repo", "-")
    # Never publish to a repository other than the one gh will actually use.
    if repo and detected["repo"] != repo:
        raise IntakeError(
            f"record targets {repo} but cwd is {detected['repo'] or '-'}; "
            "refusing to publish to the wrong repo"
        )
    result = publish_record(record, dry_run=args.dry_run, cwd=cwd)
    print(
        f"{record.path.name}: main=#{result['main']} "
        f"children={len(result['children'])} (dry-run={args.dry_run})"
    )


def cmd_show(args: argparse.Namespace) -> None:
    root = find_root(args.root)
    record = resolve(root, args.ref)
    meta = record.meta()
    print(f"{record.path.name}  {meta.get('title', '')}")
    print(f"mode={meta.get('mode', '-')} kind={meta.get('kind', '-')} repo={meta.get('repo', '-')}")
    print(
        f"main={meta.get('main') or '-'}  children={meta.get('children') or '-'}  "
        f"plan={meta.get('plan') or '-'}"
    )
    in_breakdown = False
    index = 0
    for line in record.lines:
        if line.startswith("## "):
            in_breakdown = line.strip() == "## 拆解"
            continue
        if in_breakdown and re.match(r"^- \[[ xX]\] ", line):
            index += 1
            mark = "x" if line[3] in "xX" else " "
            print(f"  {index:>2}. [{mark}] {line[6:]}")


def cmd_status(args: argparse.Namespace) -> None:
    root = find_root(args.root)
    rows = []
    for record in all_records(root):
        meta = record.meta()
        rows.append(
            {
                "id": meta.get("id", record.path.stem[:3]),
                "title": meta.get("title", ""),
                "kind": meta.get("kind", "-"),
                "mode": meta.get("mode", "-"),
                "main": meta.get("main") or "",
                "children": len([c for c in meta.get("children", "").split(",") if c.strip()]),
                "plan": meta.get("plan") or "",
                "updated": meta.get("updated", "-"),
                "file": record.path.name,
            }
        )
    if args.json:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
        return
    if not rows:
        print("no change records")
        return
    print(f"{'id':4} {'kind':8} {'mode':7} {'main':5} {'kids':5} {'plan':5} {'updated':19}  file")
    for row in rows:
        print(
            f"{row['id']:4} {row['kind']:8} {row['mode']:7} {row['main'] or '-':5} "
            f"{row['children']:<5} {row['plan'] or '-':5} {row['updated']:19}  {row['file']}"
        )


def cmd_check(args: argparse.Namespace) -> None:
    root = find_root(args.root)
    problems: list[str] = []
    for record in all_records(root):
        meta = record.meta()
        ident = meta.get("id", record.path.name)
        mode = meta.get("mode", "")
        main = meta.get("main", "")
        children = [c for c in meta.get("children", "").split(",") if c.strip()]
        plan = meta.get("plan", "")
        if mode == "github":
            if not main:
                problems.append(f"{ident}: github record has no main issue")
            if plan:
                problems.append(f"{ident}: github record has a local plan binding")
        elif mode == "local":
            if not plan:
                problems.append(f"{ident}: local record has no plan-flow binding")
            if main or children:
                problems.append(f"{ident}: local record has issue bindings")
        else:
            problems.append(f"{ident}: unknown mode '{mode}'")
    if problems:
        print("\n".join(problems))
        if args.strict:
            sys.exit(1)
    else:
        print(f"ok: {len(all_records(root))} records, all bound consistently")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser("init", help="create changes/README.md once per repo")
    p_init.add_argument("--root")
    p_init.set_defaults(func=cmd_init)

    p_init_plans = sub.add_parser("init-plans", help="create the minimum plans/README.md contract")
    p_init_plans.add_argument("--root")
    p_init_plans.set_defaults(func=cmd_init_plans)

    p_probe = sub.add_parser("probe", help="detect GitHub remote, gh auth and issue permission")
    p_probe.add_argument("--cwd")
    p_probe.add_argument("--json", action="store_true")
    p_probe.set_defaults(func=cmd_probe)

    p_new = sub.add_parser("new", help="route a proposed change into a record")
    p_new.add_argument("title")
    p_new.add_argument("--kind", required=True, choices=KINDS)
    p_new.add_argument("--goal")
    p_new.add_argument("--task", action="append", default=[])
    p_new.add_argument("--slug")
    p_new.add_argument("--mode", choices=MODES, help="rehearsal override; normally probed")
    p_new.add_argument("--repo", help="owner/name override for --mode github")
    p_new.add_argument("--cwd", help="repository to probe (defaults to the working directory)")
    p_new.add_argument("--root")
    p_new.set_defaults(func=cmd_new)

    p_bind = sub.add_parser("bind", help="write back issue numbers or a plan-flow id")
    p_bind.add_argument("ref")
    p_bind.add_argument("--main")
    p_bind.add_argument("--child", action="append", default=[])
    p_bind.add_argument("--plan")
    p_bind.add_argument("--note")
    p_bind.add_argument("--root")
    p_bind.set_defaults(func=cmd_bind)

    p_publish = sub.add_parser("publish", help="create the GitHub issues and bind their numbers")
    p_publish.add_argument("ref")
    p_publish.add_argument("--dry-run", action="store_true", help="print gh commands without running them")
    p_publish.add_argument("--cwd", help="repository gh should target (defaults to --root's parent)")
    p_publish.add_argument("--root")
    p_publish.set_defaults(func=cmd_publish)

    p_show = sub.add_parser("show", help="numbered breakdown of one record")
    p_show.add_argument("ref")
    p_show.add_argument("--root")
    p_show.set_defaults(func=cmd_show)

    p_status = sub.add_parser("status", help="table of all routed changes")
    p_status.add_argument("--json", action="store_true")
    p_status.add_argument("--root")
    p_status.set_defaults(func=cmd_status)

    p_check = sub.add_parser("check", help="assert every record is bound consistently")
    p_check.add_argument("--strict", action="store_true", help="exit non-zero on any problem")
    p_check.add_argument("--root")
    p_check.set_defaults(func=cmd_check)

    return parser


def main() -> None:
    args = build_parser().parse_args()
    try:
        args.func(args)
    except IntakeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()
