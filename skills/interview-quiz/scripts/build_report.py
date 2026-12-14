#!/usr/bin/env python3
"""interview-quiz builder: compile a session record folder into one
self-contained comparison HTML report.

Reads a session directory written by the interview flow:

    <dir>/session.json
    <dir>/q01.json q02.json ... qNN.json
    <dir>/corrections.json (optional, produced by apply-corrections)

and writes ONE html file with the records embedded as JSON. No CDN, no web
font, no remote image, no runtime fetch. The page ships a client-side
correction editor (localStorage) whose export can be folded back into the
records with `apply-corrections` and re-built.

Standard library only. Python 3.9+.

Usage:
    python3 build_report.py check <dir>
    python3 build_report.py build <dir> [--out FILE] [--date 'YYYY-MM-DD HH:MM:SS']
    python3 build_report.py apply-corrections <dir> corrections.json
                             [--out FILE] [--date ...] [--no-rebuild]

Exit codes: 0 ok, 1 validation/semantic problems found, 2 missing input.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List

UTC8 = timezone(timedelta(hours=8))

VERDICTS = ("correct", "partial", "wrong", "skipped")
POINTS = {"correct": 1.0, "partial": 0.5, "wrong": 0.0, "skipped": 0.0}
Q_TYPES = ("mcq", "open")
STATUS = ("completed", "terminated")

Q_REQUIRED = ("id", "seq", "type", "topic", "difficulty", "project_tied",
              "question", "reference", "hint", "user_answer", "verdict",
              "feedback", "derived")
MAIN_EXTRA = ("options",)


# ---------------------------------------------------------------------------
# session loading + validation
# ---------------------------------------------------------------------------

def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def q_items(rec: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Main item plus derived items, in display order."""
    items = [rec]
    for i, d in enumerate(rec.get("derived") or []):
        d = dict(d)
        d.setdefault("id", f"{rec.get('id')}#{i}")
        d["_derived_index"] = i
        items.append(d)
    return items


def check_session(dir_path: Path) -> List[str]:
    """Return the list of validation problems (empty = clean)."""
    problems: List[str] = []
    session_file = dir_path / "session.json"
    if not session_file.is_file():
        return [f"missing {session_file.name}"]
    try:
        session = load_json(session_file)
    except json.JSONDecodeError as exc:
        return [f"session.json is not valid JSON: {exc}"]

    for field in ("schema", "id", "created_at", "ended_at", "status",
                  "focus", "language", "count_planned", "main_answered",
                  "derived_answered"):
        if field not in session:
            problems.append(f"session.json: missing field '{field}'")
    if session.get("status") not in STATUS:
        problems.append(f"session.json: status must be one of {STATUS}")

    files = sorted(p for p in dir_path.glob("q*.json") if p.name.endswith(".json"))
    expected = list(f"q{i:02d}.json" for i in range(1, session.get("count_planned") + 1)) \
        if isinstance(session.get("count_planned"), int) else None
    if expected and [p.name for p in files] != expected[: len(files)] and len(files) != len(expected):
        problems.append(f"expected question files {expected}, found {[p.name for p in files]}")

    main_count = 0
    derived_count = 0
    computed = {v: 0 for v in VERDICTS}
    computed_d = {v: 0 for v in VERDICTS}

    for idx, path in enumerate(files, start=1):
        try:
            rec = load_json(path)
        except json.JSONDecodeError as exc:
            problems.append(f"{path.name}: not valid JSON: {exc}")
            continue

        if rec.get("id") != f"q{idx:02d}":
            problems.append(f"{path.name}: id must be q{idx:02d}, got {rec.get('id')!r}")
        if rec.get("seq") != idx:
            problems.append(f"{path.name}: seq must be {idx}, got {rec.get('seq')!r}")
        for field in Q_REQUIRED + MAIN_EXTRA:
            if field not in rec:
                problems.append(f"{path.name}: missing field '{field}'")
        if rec.get("type") not in Q_TYPES:
            problems.append(f"{path.name}: type must be one of {Q_TYPES}")
        if rec.get("verdict") not in VERDICTS:
            problems.append(f"{path.name}: verdict must be one of {VERDICTS}")
        if not rec.get("question"):
            problems.append(f"{path.name}: question must be non-empty")
        ref = rec.get("reference") or {}
        for field in ("answer", "explanation"):
            if not ref.get(field):
                problems.append(f"{path.name}: reference.{field} must be non-empty")
        if rec.get("type") == "mcq":
            opts = rec.get("options") or []
            if not 2 <= len(opts) <= 5:
                problems.append(f"{path.name}: mcq needs 2-5 options, got {len(opts)}")
            letters = [o.get("key") for o in opts]
            if ref.get("answer") not in letters:
                problems.append(f"{path.name}: reference.answer must match an option key")
        ua = rec.get("user_answer")
        if ua is not None:
            if not isinstance(ua, dict):
                problems.append(f"{path.name}: user_answer must be an object or null")
            elif "text" not in ua:
                problems.append(f"{path.name}: user_answer must carry a 'text' key")
        fb = rec.get("feedback") or {}
        if not fb.get("summary"):
            problems.append(f"{path.name}: feedback.summary must be non-empty")
        if not isinstance(fb.get("suggestions"), list):
            problems.append(f"{path.name}: feedback.suggestions must be a list")

        computed[rec.get("verdict")] = computed.get(rec.get("verdict"), 0) + 1
        main_count += 1
        for d in rec.get("derived") or []:
            for field in ("type", "topic", "difficulty", "question", "reference",
                          "hint", "user_answer", "verdict", "feedback"):
                if field not in d:
                    problems.append(f"{path.name}: derived[{d.get('_derived_index', '?')}]: missing '{field}'")
            if d.get("type") not in Q_TYPES:
                problems.append(f"{path.name}: derived type must be one of {Q_TYPES}")
            if d.get("type") == "mcq":
                letters = [o.get("key") for o in d.get("options") or []]
                refd = d.get("reference") or {}
                if refd.get("answer") not in letters:
                    problems.append(f"{path.name}: derived reference.answer must match an option key")
            if d.get("verdict") not in VERDICTS:
                problems.append(f"{path.name}: derived verdict must be one of {VERDICTS}")
            computed_d[d.get("verdict")] = computed_d.get(d.get("verdict"), 0) + 1
            derived_count += 1

    if not files:
        problems.append("no question records found")
    if session.get("main_answered") != main_count:
        problems.append(f"session.json: main_answered={session.get('main_answered')} but found {main_count} records")
    if session.get("derived_answered") != derived_count:
        problems.append(f"session.json: derived_answered={session.get('derived_answered')} but found {derived_count}")
    for label, counts, key in (("main", computed, "verdict_counts"),
                               ("derived", computed_d, "derived_verdict_counts")):
        if session.get(key) != counts:
            problems.append(f"session.json: {key}={session.get(key)} does not match records ({counts})")
    return problems


# ---------------------------------------------------------------------------
# summary computation (shared with the HTML)
# ---------------------------------------------------------------------------

def flatten_corrections(dir_path: Path) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for path in sorted(dir_path.glob("q*.json")):
        try:
            rec = load_json(path)
        except json.JSONDecodeError:
            continue
        for item, derived_index in [
            (rec, None),
            *[ (d, i) for i, d in enumerate(rec.get("derived") or []) ],
        ]:
            for c in item.get("corrections") or []:
                out.append({
                    "id": rec.get("id"),
                    "derived_index": derived_index,
                    "verdict": c.get("verdict"),
                    "choice": c.get("choice"),
                    "note": c.get("note"),
                    "original": c.get("original"),
                    "at": c.get("at"),
                })
    return out


def build_html(session: Dict[str, Any], records: List[Dict[str, Any]],
               corrections: List[Dict[str, Any]], generated_at: str) -> str:
    payload = json.dumps(
        {"session": session, "records": records, "corrections": corrections},
        ensure_ascii=False,
    ).replace("</", "<\\/")
    html = TEMPLATE.replace("@PAYLOAD@", payload)
    html = html.replace("@GENERATED@", generated_at).replace("@SID@", str(session.get("id")))
    return html


# ---------------------------------------------------------------------------
# commands
# ---------------------------------------------------------------------------

def cmd_check(args: argparse.Namespace) -> int:
    dir_path = Path(args.dir)
    if not dir_path.is_dir():
        print(f"not a directory: {dir_path}", file=sys.stderr)
        return 2
    problems = check_session(dir_path)
    if problems:
        for p in problems:
            print(f"  ! {p}")
        print(f"{len(problems)} problem(s) in {dir_path}")
        return 1
    files = list(dir_path.glob("q*.json"))
    print(f"ok: {dir_path.name} — session + {len(files)} question record(s), no problems")
    return 0


def cmd_build(args: argparse.Namespace) -> int:
    dir_path = Path(args.dir)
    if not dir_path.is_dir():
        print(f"not a directory: {dir_path}", file=sys.stderr)
        return 2
    problems = check_session(dir_path)
    if problems:
        for p in problems:
            print(f"  ! {p}", file=sys.stderr)
        print(f"refusing to build: {len(problems)} problem(s); fix the records first", file=sys.stderr)
        return 1
    session = load_json(dir_path / "session.json")
    records = [load_json(p) for p in sorted(dir_path.glob("q*.json"))]
    corrections = flatten_corrections(dir_path)
    out = Path(args.out) if args.out else dir_path / "report.html"
    out.write_text(build_html(session, records, corrections, args.date), encoding="utf-8")
    print(f"built {out} ({len(records)} questions, {len(corrections)} correction(s), "
          f"generated {args.date})")
    return 0


def cmd_apply_corrections(args: argparse.Namespace) -> int:
    dir_path = Path(args.dir)
    if not dir_path.is_dir():
        print(f"not a directory: {dir_path}", file=sys.stderr)
        return 2
    try:
        payload = load_json(Path(args.file))
    except (json.JSONDecodeError, OSError) as exc:
        print(f"cannot read corrections file: {exc}", file=sys.stderr)
        return 2
    now = datetime.now(UTC8).strftime("%Y-%m-%d %H:%M:%S")
    records = {load_json(p)["id"]: (p, load_json(p)) for p in sorted(dir_path.glob("q*.json"))}

    def apply_item(rec: Dict[str, Any], item: Dict[str, Any],
                   label: str) -> None:
        if item.get("answer") is not None:
            rec.setdefault("user_answer", {})
            if isinstance(rec["user_answer"], dict):
                rec["user_answer"]["text"] = item["answer"]
        if item.get("verdict") in VERDICTS:
            rec["verdict"] = item["verdict"]
        if item.get("choice") is not None:
            rec.setdefault("user_answer", {})
            if isinstance(rec["user_answer"], dict):
                rec["user_answer"]["answer"] = item["choice"]
        rec.setdefault("corrections", []).append({
            "original": item.get("original"),
            "verdict": item.get("verdict"),
            "answer": item.get("answer"),
            "choice": item.get("choice"),
            "note": item.get("note"),
            "at": now,
        })

    touched: Dict[str, Path] = {}
    unknown: List[str] = []
    for entry in payload.get("items", []):
        qid = entry.get("id")
        if qid not in records:
            unknown.append(f"id {qid!r}")
            continue
        path, rec = records[qid]
        idx = entry.get("derived_index")
        if idx is None:
            target = rec
        else:
            derived = rec.get("derived") or []
            if idx >= len(derived):
                unknown.append(f"{qid} derived[{idx}]")
                continue
            target = derived[idx]
        choice = entry.get("choice")
        if choice is not None:
            keys = [o.get("key") for o in target.get("options") or []]
            if target.get("type") != "mcq" or choice not in keys:
                unknown.append(f"{qid}" + (f" derived[{idx}]" if idx is not None else "")
                               + f": choice {choice!r} is not an option key")
                continue
        apply_item(target, entry, f"{qid} main" if idx is None else f"{qid} derived[{idx}]")
        touched[qid] = path
    if unknown:
        print(f"unknown correction target(s): {', '.join(unknown)} — nothing written", file=sys.stderr)
        return 1

    # recompute the session counts so the records stay consistent
    session = load_json(dir_path / "session.json")
    recomputed = {v: 0 for v in VERDICTS}
    recomputed_d = {v: 0 for v in VERDICTS}
    for path, rec in records.values():
        recomputed[rec.get("verdict")] = recomputed.get(rec.get("verdict"), 0) + 1
        for d in rec.get("derived") or []:
            recomputed_d[d.get("verdict")] = recomputed_d.get(d.get("verdict"), 0) + 1
    session["verdict_counts"] = recomputed
    session["derived_verdict_counts"] = recomputed_d
    (dir_path / "session.json").write_text(
        json.dumps(session, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for qid, path in touched.items():
        path.write_text(
            json.dumps(records[qid][1], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"applied {len(payload.get('items', []))} correction(s) to {len(touched)} record(s)")

    if not args.no_rebuild:
        ns = argparse.Namespace(dir=str(dir_path), out=args.out, date=args.date)
        return cmd_build(ns)
    return 0


# ---------------------------------------------------------------------------
# HTML template (self-contained: embedded CSS + JS, records as JSON payload)
# ---------------------------------------------------------------------------

TEMPLATE = r"""<!doctype html>
<html lang="zh-CN" data-theme="light">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>面试对比报告</title>
<style>
:root{
  --bg:#f6f7f9;--card:#ffffff;--ink:#1a1d23;--muted:#667085;--line:#d0d5dd;
  --accent:#0b5fff;--accent-soft:#eaf1ff;--soft:#f8fafc;
  --ok-ink:#12805a;--ok-bg:#e7f5ee;--warn-ink:#9a6700;--warn-bg:#fff4d6;
  --bad-ink:#c0262d;--bad-bg:#fdecec;--skip-ink:#667085;--skip-bg:#eceef1;
}
[data-theme="dark"]{
  --bg:#0f1216;--card:#171b21;--ink:#e8eaed;--muted:#9aa3af;--line:#2a3038;
  --accent:#5b9dff;--accent-soft:#16233c;--soft:#1c2129;
  --ok-ink:#4cc38f;--ok-bg:#0f2a1f;--warn-ink:#e8b33c;--warn-bg:#2b230d;
  --bad-ink:#ff7b81;--bad-bg:#2d1215;--skip-ink:#9aa3af;--skip-bg:#22262d;
}
@media (prefers-color-scheme: dark){
  [data-theme="auto"]{
    --bg:#0f1216;--card:#171b21;--ink:#e8eaed;--muted:#9aa3af;--line:#2a3038;
    --accent:#5b9dff;--accent-soft:#16233c;--soft:#1c2129;
    --ok-ink:#4cc38f;--ok-bg:#0f2a1f;--warn-ink:#e8b33c;--warn-bg:#2b230d;
    --bad-ink:#ff7b81;--bad-bg:#2d1215;--skip-ink:#9aa3af;--skip-bg:#22262d;
  }
}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);
  font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif;
  font-size:14px;line-height:1.65}
button{font:inherit;color:inherit;background:none;border:1px solid var(--line);
  border-radius:8px;padding:5px 11px;cursor:pointer}
button:hover{border-color:var(--accent);color:var(--accent)}
button.on{background:var(--accent);border-color:var(--accent);color:#fff}
code{background:var(--soft);border-radius:6px;padding:1px 6px;font-size:12px}
.layout{max-width:1240px;margin:0 auto;display:grid;grid-template-columns:248px minmax(0,1fr);padding:0 14px}
.side{position:sticky;top:0;height:100vh;overflow:auto;padding:18px 12px 18px 4px;border-right:1px solid var(--line)}
.side-title{font-size:11px;font-weight:800;letter-spacing:.08em;text-transform:uppercase;color:var(--muted);margin:0 0 8px;padding:0 10px}
#menu{display:flex;flex-direction:column;gap:2px}
.mi{display:flex;align-items:center;gap:8px;padding:7px 10px;border-radius:9px;text-decoration:none;color:var(--ink);font-size:13px}
.mi:hover{background:var(--soft)}
.mi.active{background:var(--accent-soft);color:var(--accent);font-weight:700;box-shadow:inset 2px 0 0 var(--accent)}
.mi .dot{width:9px;height:9px;border-radius:50%;flex:0 0 auto}
.dot.correct{background:var(--ok-ink)}.dot.partial{background:var(--warn-ink)}.dot.wrong{background:var(--bad-ink)}.dot.skipped{background:var(--skip-ink)}
.mi .mt{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.mi .md{margin-left:auto;font-size:10px;color:var(--muted)}
.menu-empty{padding:8px 10px;color:var(--muted);font-size:12px;font-style:italic}
.content{padding:16px 14px 70px 20px;min-width:0}
.masthead{position:sticky;top:0;z-index:20;background:var(--bg);display:flex;justify-content:space-between;align-items:flex-start;gap:14px;
  flex-wrap:wrap;padding:4px 0 14px;border-bottom:2px solid var(--ink)}
.masthead h1{margin:0 0 4px;font-size:23px;line-height:1.25}
.meta{color:var(--muted);font-size:12px;margin:0}
.meta b{color:var(--ink);font-weight:600}
.toolbar{display:flex;gap:8px;flex-wrap:wrap}
.summary{display:grid;grid-template-columns:auto 1fr;gap:18px;margin:18px 0;
  padding:16px 18px;background:var(--card);border:1px solid var(--line);border-radius:14px}
.score b{font-size:34px;font-weight:800;letter-spacing:-0.02em;display:block}
.score span{color:var(--muted);font-size:12px}
.chips{display:flex;flex-wrap:wrap;gap:8px;align-content:flex-start}
.chip{display:inline-flex;align-items:center;gap:6px;padding:4px 11px;border-radius:999px;
  font-size:12px;font-weight:700;background:var(--soft);border:1px solid var(--line)}
.chip.ok{color:var(--ok-ink);background:var(--ok-bg);border-color:transparent}
.chip.warn{color:var(--warn-ink);background:var(--warn-bg);border-color:transparent}
.chip.bad{color:var(--bad-ink);background:var(--bad-bg);border-color:transparent}
.chip.skip{color:var(--skip-ink);background:var(--skip-bg);border-color:transparent}
.chip.topic{cursor:pointer;font-weight:600}
.chip.topic.on{background:var(--accent);color:#fff;border-color:var(--accent)}
.chip small{opacity:.7;font-weight:500}
.filterbar{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin:6px 0 16px}
.filterbar .gap{width:8px}
#count{color:var(--muted);font-size:12px;margin-left:auto}
.qcard{background:var(--card);border:1px solid var(--line);border-radius:14px;
  padding:16px 18px;margin-bottom:14px}
.chead{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.chead .no{font-weight:800;font-size:15px}
.tag{font-size:11px;font-weight:700;padding:2px 8px;border-radius:6px;background:var(--soft);
  border:1px solid var(--line);color:var(--muted)}
.tag.type-mcq{color:var(--accent);background:var(--accent-soft);border-color:transparent}
.vbadge{margin-left:auto;font-size:12px;font-weight:800;padding:3px 11px;border-radius:999px}
.vbadge.correct{color:var(--ok-ink);background:var(--ok-bg)}
.vbadge.partial{color:var(--warn-ink);background:var(--warn-bg)}
.vbadge.wrong{color:var(--bad-ink);background:var(--bad-bg)}
.vbadge.skipped{color:var(--skip-ink);background:var(--skip-bg)}
.stem{font-size:15px;font-weight:600;margin:10px 0 8px}
.hint{color:var(--muted);font-size:13px;margin:0 0 6px}
.options{display:grid;gap:7px;margin:10px 0}
.opt{display:flex;gap:9px;align-items:flex-start;padding:9px 11px;border:1px solid var(--line);
  border-radius:10px;background:var(--card);font-size:13.5px}
.opt .k{font-weight:800;min-width:20px;height:20px;border-radius:6px;background:var(--soft);
  display:inline-flex;align-items:center;justify-content:center;font-size:12px}
.opt.ok{border-color:var(--ok-ink);background:var(--ok-bg)}
.opt.ok .k{background:var(--ok-ink);color:#fff}
.opt.chosen{border-color:var(--accent);box-shadow:inset 2px 0 0 var(--accent)}
.opt.chosen.ok{box-shadow:inset 2px 0 0 var(--ok-ink)}
.opt.chosen.bad{border-color:var(--bad-ink);background:var(--bad-bg)}
.opt .mark{margin-left:auto;font-size:11px;font-weight:700;color:var(--muted)}
.opt.ok .mark{color:var(--ok-ink)}
.cmp{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin:10px 0}
.cmp .col{border:1px solid var(--line);border-radius:10px;padding:11px 13px;background:var(--soft)}
.cmp .col.ref{background:var(--card)}
.cmp h5{margin:0 0 6px;font-size:11px;letter-spacing:.07em;text-transform:uppercase;color:var(--muted)}
.cmp .ans{font-weight:700;margin-bottom:4px}
.empty{color:var(--muted);font-style:italic}
.fb{border-left:3px solid var(--accent);padding:8px 12px;background:var(--accent-soft);
  border-radius:0 8px 8px 0;margin:10px 0;font-size:13px}
.fb h5{margin:0 0 4px;font-size:11px;letter-spacing:.07em;text-transform:uppercase;color:var(--accent)}
.fb ul{margin:5px 0 0;padding-left:18px}
details.derived{margin:12px 0 2px;border-top:1px dashed var(--line);padding-top:10px}
details.derived summary{cursor:pointer;font-weight:700;font-size:13px;color:var(--accent)}
.ditem{border-left:3px solid var(--line);margin:12px 0 0;padding:4px 0 4px 13px}
.ditem h6{margin:0 0 5px;font-size:13px}
.fixbar{display:flex;gap:8px;align-items:center;margin-top:12px;padding-top:10px;
  border-top:1px solid var(--line)}
.corr-note{font-size:12px;color:var(--warn-ink)}
.corrections{margin:6px 0 0;font-size:12px;color:var(--muted)}
.corrections li{margin:2px 0}
#tableview{display:none}
#tableview.show{display:block}
table{width:100%;border-collapse:collapse;background:var(--card);
  border:1px solid var(--line);border-radius:12px;overflow:hidden;font-size:13px}
th,td{padding:9px 11px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}
th{background:var(--soft);font-size:11px;letter-spacing:.06em;text-transform:uppercase;color:var(--muted)}
tr.derivedrow td{padding-left:26px;color:var(--muted)}
.modal{position:fixed;inset:0;background:rgba(10,12,16,.55);display:none;align-items:center;
  justify-content:center;z-index:50;padding:18px}
.modal.show{display:flex}
.mbox{background:var(--card);border:1px solid var(--line);border-radius:14px;
  width:min(560px,100%);padding:18px 20px;max-height:86vh;overflow:auto}
.mbox h3{margin:0 0 4px;font-size:15px}
.mbox p.ctx{color:var(--muted);font-size:12.5px;margin:0 0 12px}
.mbox label{display:block;font-size:12px;font-weight:700;color:var(--muted);margin:10px 0 4px}
.mbox textarea,.mbox select{width:100%;font:inherit;padding:8px 10px;border:1px solid var(--line);
  border-radius:9px;background:var(--bg);color:var(--ink);resize:vertical}
.mbtns{display:flex;gap:9px;justify-content:flex-end;margin-top:16px}
.mbtns .primary{background:var(--accent);color:#fff;border-color:var(--accent);font-weight:700}
#export{margin:0 0 18px}
.refa strong{font-weight:700}
footer{margin-top:26px;color:var(--muted);font-size:11.5px;border-top:1px solid var(--line);
  padding-top:12px}
@media (max-width:760px){.cmp{grid-template-columns:1fr}.summary{grid-template-columns:1fr}}
@media (max-width:900px){
  .layout{grid-template-columns:1fr;padding:0 10px}
  .side{position:static;height:auto;overflow:visible;border-right:0;border-bottom:1px solid var(--line);padding:12px 2px}
  #menu{flex-direction:row;overflow-x:auto;gap:6px}
  .mi{flex:0 0 auto;border:1px solid var(--line)}
  .mi.active{box-shadow:none;background:var(--accent-soft)}
  .md{display:none}
  .content{padding:12px 4px 60px}
  .masthead{top:0;z-index:25}
}
</style>
</head>
<body>
<div class="layout">
  <nav class="side">
    <div class="side-title">题目索引</div>
    <div id="menu"></div>
  </nav>
  <div class="content">
  <header class="masthead">
    <div>
      <h1>面试对比报告</h1>
      <p class="meta" id="meta"></p>
    </div>
    <div class="toolbar">
      <button data-t="auto">自动</button>
      <button data-t="light">浅色</button>
      <button data-t="dark">深色</button>
      <span class="gap"></span>
      <button id="viewCards">卡片对比</button>
      <button id="viewTable">全表对比</button>
      <button id="export">导出纠错 JSON</button>
    </div>
  </header>

  <section class="summary" id="summary"></section>
  <div class="filterbar" id="filterbar"></div>

  <main id="cards"></main>
  <section id="tableview"></section>
  <div id="countwrap"></div>

  <footer>
    生成于 @GENERATED@（UTC+8）· 会话 <code>@SID@</code> ·
    报告由 <code>build_report.py build</code> 从会话记录生成；纠错请编辑后导出 JSON，
    再用 <code>build_report.py apply-corrections &lt;会话目录&gt; corrections.json</code> 合并重建。
  </footer>
  </div>
</div>

<div class="modal" id="modal">
  <div class="mbox">
    <h3 id="mtitle">纠错</h3>
    <p class="ctx" id="mctx"></p>
    <label>修正后的「我的回答」</label>
    <textarea id="fAnswer" rows="4"></textarea>
    <label>判定</label>
    <select id="fVerdict">
      <option value="correct">答对</option>
      <option value="partial">部分正确</option>
      <option value="wrong">答错</option>
      <option value="skipped">跳过</option>
    </select>
    <label>纠错说明（可选）</label>
    <textarea id="fNote" rows="2" placeholder="例如：当时混淆了宏任务与微任务的触发时机"></textarea>
    <div class="mbtns">
      <button id="mCancel">取消</button>
      <button id="mSave" class="primary">保存纠错</button>
    </div>
  </div>
</div>

<script type="application/json" id="payload">@PAYLOAD@</script>
<script>
"use strict";
const DATA = JSON.parse(document.getElementById("payload").textContent);
const S = DATA.session, QS = DATA.records;
const CORR = (DATA.corrections || []).map(c => ({...c, key: c.id + (c.derived_index === null || c.derived_index === undefined ? "" : "#" + c.derived_index)}));
const LS = "izq." + S.id;
let fixes = {};
try { fixes = JSON.parse(localStorage.getItem(LS) || "{}") || {}; } catch (e) { fixes = {}; }
function corrOf(key){ return CORR.filter(c => c.key === key); }

const V_LABEL = {correct:"答对", partial:"部分正确", wrong:"答错", skipped:"跳过"};
const V_CLS = {correct:"ok", partial:"warn", wrong:"bad", skipped:"skip"};
function points(v){ return v==="correct"?1 : v==="partial"?0.5 : 0; }
function esc(s){ return String(s==null?"":s).replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;"); }
function md(src){
  if (src==null || String(src).trim()==="") return '<p class="empty">（未作答）</p>';
  let t = esc(src);
  t = t.replace(/`([^`]+)`/g,"<code>$1</code>").replace(/\*\*([^*]+)\*\*/g,"<strong>$1</strong>");
  return t.split(/\n{2,}/).map(b=>{
    b=b.trim(); if(!b) return "";
    if(/^#{1,4}\s/.test(b)) return "<h4>"+b.replace(/^#{1,4}\s*/,"")+"</h4>";
    if(/^[-*]\s/.test(b)) return "<ul>"+b.split("\n").filter(l=>/^[-*]\s/.test(l)).map(l=>"<li>"+l.replace(/^[-*]\s*/,"")+"</li>").join("")+"</ul>";
    return "<p>"+b.replace(/\n/g,"<br>")+"</p>";
  }).filter(Boolean).join("");
}
function flatItems(){
  const out = [];
  for (const q of QS){
    out.push({...q, key:q.id, kind:"main"});
    (q.derived||[]).forEach((d,i)=>out.push({...d, key:q.id+"#"+i, kind:"derived", qid:q.id}));
  }
  return out;
}
const ITEMS = flatItems();
function fixOf(key){ const f = fixes[key]; if (f) return f; const p = corrOf(key); return p.length ? p[p.length-1] : null; }
function effVerdict(item){ const f = fixOf(item.key); return f && f.verdict ? f.verdict : item.verdict; }
function effAnswer(item){ const f = fixOf(item.key); return f && "text" in f ? (f.text==null?"":f.text) : ((item.user_answer||{}).text || null); }

const state = { theme:"auto", view:"cards", vf:"all", tf:null, ty:"all" };
try {
  const st = JSON.parse(localStorage.getItem(LS+".state") || "{}");
  if (st.theme) state.theme = st.theme;
} catch (e) {}
function saveState(){ localStorage.setItem(LS+".state", JSON.stringify(state)); }

/* ---------- header + summary ---------- */
function renderMeta(){
  const st = S.status==="completed" ? "已完成" : "已终止";
  document.getElementById("meta").innerHTML =
    "<b>"+esc(S.focus)+"</b> · 会话 "+esc(S.id)+" · "+esc(S.status_text||st)+" · "+esc(S.project||"未关联项目")+
    "<br>计划 "+S.count_planned+" 题 · 已答 "+S.main_answered+" 主题 / "+S.derived_answered+" 衍生题 · 记录时间 "+esc(S.created_at)+" ~ "+esc(S.ended_at)+"（UTC+8）";
}
function renderSummary(){
  let got=0, total=ITEMS.length;
  const counts={correct:0,partial:0,wrong:0,skipped:0};
  const topics={};
  for (const it of ITEMS){
    const v=effVerdict(it); counts[v]++; got+=points(v);
    (topics[it.topic] = topics[it.topic] || {total:0, got:0});
    topics[it.topic].total++; topics[it.topic].got+=points(v);
  }
  const pct = total ? Math.round(100*got/total) : 0;
  const chip=(cls,label,n)=>'<span class="chip '+cls+'">'+label+" "+n+"</span>";
  let topicsHtml = Object.entries(topics).map(([t,v]) =>
    '<button class="chip topic'+(state.tf===t?" on":"")+'" data-topic="'+esc(t)+'">'+esc(t)+" <small>"+Math.round(100*v.got/v.total)+"%</small></button>").join("");
  document.getElementById("summary").innerHTML =
    '<div class="score"><b>'+pct+'%</b><span>'+Math.round(got*10)/10+" / "+total+" 分（答对 1 · 部分 0.5 · 答错/跳过 0）</span></div>"+
    '<div class="chips">'+chip("ok","答对",counts.correct)+chip("warn","部分",counts.partial)+chip("bad","答错",counts.wrong)+chip("skip","跳过",counts.skipped)+"<span class='gap' style='width:8px'></span>"+topicsHtml+"</div>";
}
function renderFilterbar(){
  const bar=document.getElementById("filterbar");
  const verdicts=[["all","全部"],["correct","答对"],["partial","部分"],["wrong","答错"],["skipped","跳过"]];
  const types=[["all","全部题型"],["mcq","选择题"],["open","问答题"]];
  bar.innerHTML =
    verdicts.map(([v,l])=>'<button class="vf'+(state.vf===v?" on":"")+'" data-vf="'+v+'">'+l+"</button>").join("")+
    '<span class="gap"></span>'+types.map(([t,l])=>'<button class="ty'+(state.ty===t?" on":"")+'" data-ty="'+t+'">'+l+"</button>").join("")+
    (state.tf?'<button class="ty on" data-ty="all" id="clearTf">✕ 主题：'+esc(state.tf)+"</button>":"")+
    '<span class="gap"></span>';
  bar.querySelectorAll(".vf").forEach(b=>b.onclick=()=>{state.vf=b.dataset.vf;render();});
  bar.querySelectorAll(".ty").forEach(b=>b.onclick=()=>{
    if (b.id==="clearTf"){ state.tf=null; } else { state.ty=b.dataset.ty; }
    render();
  });
  document.querySelector(".summary").querySelectorAll(".chip.topic").forEach(c=>{
    c.onclick=()=>{ state.tf = state.tf===c.dataset.topic ? null : c.dataset.topic; render(); };
  });
}
function mainVisible(q){
  const v=effVerdict(q);
  if (state.vf!=="all" && v!==state.vf) return false;
  if (state.ty!=="all" && q.type!==state.ty) return false;
  if (state.tf && q.topic!==state.tf) return false;
  return true;
}
function visibleMains(){
  return QS.filter(mainVisible);
}

/* ---------- cards ---------- */
function optionsHtml(item){
  if (!item.options) return "";
  const ua = (item.user_answer||{}).answer;
  const correct = item.reference.answer;
  let h = "<div class='options'>";
  for (const o of item.options){
    const isOk = o.key===correct, isChosen = o.key===ua;
    let cls="opt"+(isOk?" ok":"")+(isChosen?" chosen":"")+(!isOk&&isChosen?" bad":"");
    let mark = isOk ? "参考答案" : (isChosen ? "我的选择" : "");
    h += '<div class="'+cls+'"><span class="k">'+esc(o.key)+"</span><span>"+esc(o.text)+"</span>"+(mark?'<span class="mark">'+mark+"</span>":"")+"</div>";
  }
  return h+"</div>";
}
function itemBlock(it, prefix){
  const v=effVerdict(it);
  const ua=(it.user_answer||{}).answer;
  let h = "<div class='cmp'><div class='col'><h5>"+prefix+"我的回答</h5>";
  if (it.type==="mcq") h += ua ? "<div class='ans'>我选 <strong>"+esc(ua)+"</strong></div>" : "";
  h += md(effAnswer(it))+"</div><div class='col ref'><h5>参考答案</h5>";
  if (it.type==="mcq" && it.reference.answer){
    const opt=(it.options||[]).find(o=>o.key===it.reference.answer);
    h += "<div class='ans'><strong>"+esc(it.reference.answer)+"</strong>"+(opt?" · "+esc(opt.text):"")+"</div>";
  } else { h += "<div class='ans refa'>"+md(it.reference.answer)+"</div>"; }
  h += md(it.reference.explanation)+"</div></div>";
  const fb = it.feedback||{};
  if (fb.summary || (fb.suggestions||[]).length){
    h += "<div class='fb'><h5>点评与建议</h5>"+md(fb.summary);
    if ((fb.suggestions||[]).length) h += "<ul>"+fb.suggestions.map(s=>"<li>"+md(s)+"</li>").join("")+"</ul>";
    h += "</div>";
  }
  const persisted = corrOf(it.key);
  if (persisted.length){
    h += "<div class='corrections'><ul>"+persisted.map(c=>
      "<li>✓ "+(c.at?"<code>"+esc(c.at)+"</code> · ":"")+"判定改为 <b>"+V_LABEL[c.verdict||""]+"</b>"+(c.note?" · "+esc(c.note):"")+"</li>").join("")+"</ul></div>";
  }
  return h;
}
function renderCards(){
  const mains = visibleMains();
  const host = document.getElementById("cards");
  host.innerHTML = mains.map(q=>{
    const v=effVerdict(q);
    let h = '<article class="qcard" id="qcard-'+q.id+'" data-key="'+q.id+'"><div class="chead">'+
      "<span class='no'>Q"+q.seq+"</span>"+
      "<span class='tag type-'+q.type'>"+(q.type==="mcq"?"选择题":"问答题")+"</span>"+
      "<span class='tag'>"+esc(q.topic)+"</span>"+
      "<span class='tag'>难度 "+q.difficulty+"/5</span>"+
      (q.project_tied?"<span class='tag'>项目相关</span>":"")+
      "<span class='vbadge "+V_CLS[v]+"'>"+V_LABEL[v]+"</span></div>"+
      '<p class="stem">'+md(q.question)+"</p>"+
      "<p class='hint'>考点："+md((q.hint||{}).point||"")+" ｜ 思路："+md((q.hint||{}).approach||"")+"</p>"+
      optionsHtml(q)+ itemBlock(q, "")+
      (q.derived&&q.derived.length ?
        "<details class='derived'><summary>衍生问题 "+q.derived.length+" 道</summary>"+
        q.derived.map((d,i)=>{
          const item={...d, key:q.id+"#"+i};
          return "<div class='ditem'><h6>"+(i+1)+". "+md(d.question)+
            "<span class='vbadge "+V_CLS[effVerdict(item)]+"' style='margin-left:8px'>"+V_LABEL[effVerdict(item)]+"</span></h6>"+
            optionsHtml(item)+ itemBlock(item, "衍生")+"</div>";
        }).join("")+"</details>":"")+
      '<div class="fixbar"><button class="fixbtn" data-key="'+q.id+'">✎ 纠错</button><button class="fixbtn" data-key="'+q.id+'" data-orig="1">还原原始</button>'+
      ((fixes[q.key]||corrOf(q.key).length)?"<span class='corr-note'>含纠错</span>":"")+
      "</div></article>";
  }).join("");
  host.querySelectorAll(".fixbtn").forEach(b=>b.onclick=()=>{
    if (b.dataset.orig){ delete fixes[b.dataset.key]; persist(); render(); }
    else openFix(b.dataset.key);
  });
  document.getElementById("countwrap").innerHTML =
    '<div id="count">显示 '+mains.length+" / "+QS.length+" 题</div>";
}

/* ---------- table ---------- */
function renderTable(){
  const mains = visibleMains();
  const cell = s => { s=String(s||""); return s.length>90 ? esc(s.slice(0,90))+"…" : esc(s); };
  let rows = mains.map(q=>{
    const v=effVerdict(q);
    let r = "<tr><td>Q"+q.seq+"</td><td>"+(q.type==="mcq"?"选择":"问答")+"</td><td>"+esc(q.topic)+"</td><td>"+cell(q.question)+
      "</td><td>"+cell(effAnswer(q))+"</td><td>"+cell(q.type==="mcq"?(q.reference.answer):( (q.reference||{}).answer ))+
      "</td><td><span class='vbadge "+V_CLS[v]+"' style='font-size:11px'>"+V_LABEL[v]+"</span></td></tr>";
    for (let i=0;i<(q.derived||[]).length;i++){
      const d=q.derived[i], dv=effVerdict({...d,key:q.id+"#"+i});
      r += "<tr class='derivedrow'><td></td><td>衍生</td><td>"+esc(d.topic)+"</td><td>"+cell(d.question)+
        "</td><td>"+cell(effAnswer({...d,key:q.id+"#"+i}))+"</td><td>"+cell(d.type==="mcq"?d.reference.answer:(d.reference||{}).answer)+
        "</td><td><span class='vbadge "+V_CLS[dv]+"' style='font-size:11px'>"+V_LABEL[dv]+"</span></td></tr>";
    }
    return r;
  }).join("");
  document.getElementById("tableview").innerHTML =
    "<table><thead><tr><th>#</th><th>题型</th><th>主题</th><th>题目</th><th>我的回答</th><th>参考答案</th><th>判定</th></tr></thead><tbody>"+(rows||"<tr><td colspan='7' style='text-align:center'>无匹配题目</td></tr>")+"</tbody></table>";
}
function renderViews(){
  const cards = state.view==="cards";
  document.getElementById("cards").style.display = cards ? "block" : "none";
  document.getElementById("tableview").classList.toggle("show", !cards);
  (cards ? renderCards : renderTable)();
}

/* ---------- left menu + scroll spy ---------- */
let spy=null;
function renderMenu(){
  const host=document.getElementById("menu");
  host.innerHTML = QS.filter(mainVisible).map(q=>{
    const v=effVerdict(q), n=(q.derived||[]).length;
    return '<a class="mi" href="#qcard-'+q.id+'" data-key="'+q.id+'"><span class="dot '+V_CLS[v]+'"></span>'+
      '<span class="mt">Q'+q.seq+' · '+esc(q.topic)+'</span>'+(n?'<span class="md">衍生'+n+'</span>':'')+'</a>';
  }).join("") || '<div class="menu-empty">无匹配题目</div>';
  host.querySelectorAll(".mi").forEach(a=>a.onclick=e=>{
    e.preventDefault();
    if (state.view!=="cards"){ state.view="cards"; renderViews(); }
    requestAnimationFrame(()=>{
      const el=document.getElementById("qcard-"+a.dataset.key);
      if (el) el.scrollIntoView({behavior:"smooth",block:"start"});
    });
  });
  observeSpy();
}
function observeSpy(){
  if (spy) spy.disconnect();
  spy=new IntersectionObserver(entries=>{
    for (const en of entries){
      if (!en.isIntersecting) continue;
      const key=en.target.dataset.key;
      document.querySelectorAll(".mi").forEach(a=>a.classList.toggle("active",a.dataset.key===key));
    }
  },{rootMargin:"0px 0px -72% 0px",threshold:0});
  document.querySelectorAll(".qcard").forEach(c=>spy.observe(c));
}

/* ---------- correction modal ---------- */
let curFix = null;
function openFix(key){
  const it = ITEMS.find(x=>x.key===key); if (!it) return;
  curFix = key;
  const f = fixOf(key);
  document.getElementById("mtitle").textContent = "纠错 · " + key + (it.kind==="derived" ? "（衍生）" : "");
  document.getElementById("mctx").textContent = it.question;
  document.getElementById("fAnswer").value = effAnswer(it) || "";
  document.getElementById("fVerdict").value = effVerdict(it);
  document.getElementById("fNote").value = f && f.note ? f.note : "";
  document.getElementById("modal").classList.add("show");
}
function closeFix(){ document.getElementById("modal").classList.remove("show"); curFix=null; }
function persist(){ localStorage.setItem(LS, JSON.stringify(fixes)); }
function render(){
  renderMeta(); renderSummary(); renderFilterbar(); renderViews(); renderMenu(); saveState();
}
document.getElementById("mCancel").onclick = closeFix;
document.getElementById("modal").onclick = e=>{ if (e.target.id==="modal") closeFix(); };
document.getElementById("mSave").onclick = ()=>{
  if (!curFix) return;
  fixes[curFix] = { text: document.getElementById("fAnswer").value,
    verdict: document.getElementById("fVerdict").value,
    note: document.getElementById("fNote").value };
  persist(); closeFix(); render();
};
document.querySelectorAll(".toolbar [data-t]").forEach(b=>{
  b.onclick = ()=>{
    state.theme=b.dataset.t;
    document.documentElement.dataset.theme=b.dataset.t;
    document.querySelectorAll(".toolbar [data-t]").forEach(x=>x.classList.toggle("on",x===b));
    saveState();
  };
});
document.getElementById("viewCards").onclick = ()=>{ state.view="cards"; render(); };
document.getElementById("viewTable").onclick = ()=>{ state.view="table"; render(); };
document.getElementById("export").onclick = ()=>{
  const items = Object.entries(fixes).map(([key,f])=>{
    const m = key.split("#");
    const base = {id:m[0]};
    if (m[1]!==undefined) base.derived_index = Number(m[1]); else base.derived_index = null;
    base.answer = f.text; base.verdict = f.verdict; base.note = f.note;
    base.original = null;
    const it = ITEMS.find(x=>x.key===key);
    if (it) base.original = {answer:(it.user_answer||{}).text, verdict:it.verdict};
    return base;
  });
  const out = {session:S.id, exported_at:new Date().toISOString(), items};
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([JSON.stringify(out,null,2)],{type:"application/json"}));
  a.download = "corrections-"+S.id+".json"; a.click(); URL.revokeObjectURL(a.href);
};

/* init */
document.documentElement.dataset.theme = state.theme;
document.querySelectorAll(".toolbar [data-t]").forEach(x=>x.classList.toggle("on",x.dataset.t===state.theme));
render();
</script>
</body>
</html>
"""


def main() -> int:
    parser = argparse.ArgumentParser(description="interview-quiz report builder")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_check = sub.add_parser("check", help="validate a session directory")
    p_check.add_argument("dir")

    p_build = sub.add_parser("build", help="build the comparison report")
    p_build.add_argument("dir")
    p_build.add_argument("--out", default=None, help="output html (default: <dir>/report.html)")
    p_build.add_argument("--date", default=None,
                         help="generation stamp 'YYYY-MM-DD HH:MM:SS' (UTC+8; default: now)")

    p_apply = sub.add_parser("apply-corrections", help="merge an exported corrections file into the records")
    p_apply.add_argument("dir")
    p_apply.add_argument("file")
    p_apply.add_argument("--out", default=None)
    p_apply.add_argument("--date", default=None)
    p_apply.add_argument("--no-rebuild", action="store_true",
                         help="merge only, do not rebuild report.html")

    args = parser.parse_args()
    if args.cmd in ("build", "apply-corrections") and not args.date:
        args.date = datetime.now(UTC8).strftime("%Y-%m-%d %H:%M:%S")
    if args.cmd == "check":
        return cmd_check(args)
    if args.cmd == "build":
        return cmd_build(args)
    return cmd_apply_corrections(args)


if __name__ == "__main__":
    sys.exit(main())
