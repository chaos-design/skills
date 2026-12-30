# Chaos Design Skills

[中文](./README.zh-CN.md)

Chaos Design Skills is a curated collection of production-oriented agent skills
maintained at <https://github.com/chaos-design/skills>. The repository packages
repeatable workflows for content extraction, bilingual reading, slide
generation, frontend presentation, one-page HTML briefs, geographic flow
visualization, and social content capture.

Each skill is distributed as a standalone folder under `skills/<name>`. A skill
contains its runtime instructions, supporting scripts, documentation, examples,
and license file so that agents can install and use it independently.

## Features

- Ready-to-install skills for common content and presentation workflows.
- Bilingual English and Chinese documentation for the repository and every
  published skill.
- Shared content pipeline through `web-markdown`, which normalizes web content
  before downstream skills process it.
- `html-brief` renders structured answers as a single offline HTML file, with
  diagram geometry and themes computed rather than written by the model.
- `live-panel` renders a running system as an always-on architecture panel, as an
  mp4 or a live page. Every frame is a pure function of time, which is what lets
  headless checks measure the layout and the log instead of trusting them.
- Self-contained generated outputs for previews, slides, and reader pages.
- Repository-level testing conventions under `tests/` for validating generated
  artifacts without mixing outputs from unrelated skills.
- Apache-2.0 licensing for the repository and each distributable skill.

## Available Skills

| Skill | Purpose | Documentation |
| --- | --- | --- |
| `bilingual-reader` | Builds bilingual reading pages with structured summaries, translations, and glossary support. | [English](./skills/bilingual-reader/README.md) / [中文](./skills/bilingual-reader/README.zh-CN.md) |
| `change-intake` | Routes a proposed change into the right tracker: probes GitHub auth and issue permission, turns features into RFC issues with children and fixes into Task Pool issues, or falls back to plan-flow in local `plans/`. | [English](./skills/change-intake/README.md) / [中文](./skills/change-intake/README.zh-CN.md) |
| `content-slides` | Converts normalized content into self-contained presentation slides. | [English](./skills/content-slides/README.md) / [中文](./skills/content-slides/README.zh-CN.md) |
| `docs-site` | Quickly creates a responsive, multi-page static documentation site from Markdown + config: auto structure, configurable navigation, Markdown/data integration, a pull-request list page with sorting/filtering/status, responsive layout and multi-page support. | [English](./skills/docs-site/README.md) / [中文](./skills/docs-site/README.zh-CN.md) |
| `frontend-slides` | Generates frontend-oriented slide pages and visual presentation material. | [English](./skills/frontend-slides/README.md) / [中文](./skills/frontend-slides/README.zh-CN.md) |
| `geo-flow-map` | Produces geographic flow map visualizations from structured movement data. | [English](./skills/geo-flow-map/README.md) / [中文](./skills/geo-flow-map/README.zh-CN.md) |
| `image-generation` | Generates images from text descriptions with zero secrets, gated by a capability check that confirms the current model supports image output before first use. | [English](./skills/image-generation/README.md) / [中文](./skills/image-generation/README.zh-CN.md) |
| `html-brief` | Renders a complex answer as one self-contained HTML brief: panel grid, flow and sequence diagrams, comparison tables, two themes and a light/dark switch. | [English](./skills/html-brief/README.md) / [中文](./skills/html-brief/README.zh-CN.md) |
| `live-panel` | Turns a system description into an always-running architecture panel, rendered to an H.264 mp4 or a live page. | [English](./skills/live-panel/README.md) / [中文](./skills/live-panel/README.zh-CN.md) |
| `plan-flow` | Turns a task into a plan file under `plans/`, tracks progress, and archives it only when every task and Definition-of-Done item is checked. | [English](./skills/plan-flow/README.md) / [中文](./skills/plan-flow/README.zh-CN.md) |
| `pr-create` | Quickly opens a pull request on a configurable base branch (default main, overridable) via `gh`: a Conventional-Commit-style title, a normalized Summary / Changes / Testing body, and a Follow-ups checklist you can fill in the real feature on later — appending to the same PR instead of opening a second one. | [English](./skills/pr-create/README.md) / [中文](./skills/pr-create/README.zh-CN.md) |
| `pr-merge` | Drives a pull request through a safe `gh` merge: judge, gate on no-conflicts and verifiably-mergeable, then merge, optionally close only explicitly-closing linked issues, delete the dev branch, and push a tag — every step a configurable variable with a safe default. | [English](./skills/pr-merge/README.md) / [中文](./skills/pr-merge/README.zh-CN.md) |
| `pr-review` | Reviews a GitHub pull request — or an uncommitted diff, a commit, a branch — and returns severity-graded findings; posts the review as a PR comment when asked. | [English](./skills/pr-review/README.md) / [中文](./skills/pr-review/README.zh-CN.md) |
| `rfc-subissue-sync` | Keeps an RFC umbrella issue's body in sync with its native GitHub sub-issues: audits drift across the body's mirror sections, assigns the next free `[NNN]` number, drafts convention-valid main and sub-issue bodies, checks them against the house contract, and renders a patched body locally for a reviewed `gh issue edit`. | [English](./skills/rfc-subissue-sync/README.md) / [中文](./skills/rfc-subissue-sync/README.zh-CN.md) |
| `task-inject` | Injects modification feedback and adjustment instructions into a task the agent is already executing; the running agent drains them at fixed checkpoints, by severity (halt / redirect / revise / note), with an audit log. | [English](./skills/task-inject/README.md) / [中文](./skills/task-inject/README.zh-CN.md) |
| `technology-selection` | Selects the technology stack, tools, and architecture for a project: inspects the file system, applies the default React + TypeScript + Vite (Tailwind/shadcn) frontend and Node.js + TypeScript backend with pnpm/Biome, and records a mandatory execution plan before any scaffolding. | [English](./skills/technology-selection/README.md) / [中文](./skills/technology-selection/README.zh-CN.md) |
| `web-markdown` | Fetches and converts web content into stable Markdown for other skills. | [English](./skills/web-markdown/README.md) / [中文](./skills/web-markdown/README.zh-CN.md) |
| `x-tweet-fetcher` | Extracts X/Twitter content for workflows that need social-source input. | [English](./skills/x-tweet-fetcher/README.md) / [中文](./skills/x-tweet-fetcher/README.zh-CN.md) |

## Website

A standalone directory site for the published skills lives under [`site/`](./site).
It renders the skills as a searchable leaderboard from real repository metadata
and git history, following the layout language of [skills.sh](https://www.skills.sh/).

```bash
cd site
npm install
npm run sync:skills   # regenerate public/data/skills.json, README copies and llms.txt
npm run build         # static export into site/out
```

The site is a fully static Next.js export. It deploys to GitHub Pages via the
`site` GitHub Actions workflow (Settings → Pages → Source: GitHub Actions) and
can be imported into Vercel with the root directory set to `site`. See
[`site/README.md`](./site/README.md) for details.

The same sync also generates [`llms.txt`](https://chaos-design.github.io/skills/llms.txt),
a plain-Markdown index for LLM crawlers that links each skill's raw `SKILL.md`
and README. The site footer links to it.

## Installation

Install a skill directly from this repository with `npx skills add`:

```bash
npx skills add https://github.com/chaos-design/skills --skill bilingual-reader
npx skills add https://github.com/chaos-design/skills --skill change-intake
npx skills add https://github.com/chaos-design/skills --skill content-slides
npx skills add https://github.com/chaos-design/skills --skill frontend-slides
npx skills add https://github.com/chaos-design/skills --skill geo-flow-map
npx skills add https://github.com/chaos-design/skills --skill image-generation
npx skills add https://github.com/chaos-design/skills --skill html-brief
npx skills add https://github.com/chaos-design/skills --skill live-panel
npx skills add https://github.com/chaos-design/skills --skill plan-flow
npx skills add https://github.com/chaos-design/skills --skill pr-create
npx skills add https://github.com/chaos-design/skills --skill pr-merge
npx skills add https://github.com/chaos-design/skills --skill pr-review
npx skills add https://github.com/chaos-design/skills --skill rfc-subissue-sync
npx skills add https://github.com/chaos-design/skills --skill task-inject
npx skills add https://github.com/chaos-design/skills --skill technology-selection
npx skills add https://github.com/chaos-design/skills --skill web-markdown
npx skills add https://github.com/chaos-design/skills --skill x-tweet-fetcher
```

Install dependencies together when a workflow requires more than one skill.
`bilingual-reader` and `content-slides` both use `web-markdown` as their content
normalization entry point:

```bash
npx skills add https://github.com/chaos-design/skills --skill web-markdown
npx skills add https://github.com/chaos-design/skills --skill bilingual-reader
npx skills add https://github.com/chaos-design/skills --skill content-slides
```

`plan-flow` and `task-inject` cover a long-running task together: plan-flow
keeps the plan as the single source of truth, while `task-inject` carries
mid-run feedback into that plan:

```bash
npx skills add https://github.com/chaos-design/skills --skill plan-flow
npx skills add https://github.com/chaos-design/skills --skill task-inject
```

`change-intake` probes the repository when a change is proposed. On a GitHub
repo with issue permission it creates RFC/Task Pool issues; otherwise it hands
the work to `plan-flow` and keeps the plan in local `plans/`:

```bash
npx skills add https://github.com/chaos-design/skills --skill change-intake
npx skills add https://github.com/chaos-design/skills --skill plan-flow
```

`web-markdown` uses `x-tweet-fetcher` as its low-level bridge for X/Twitter and
supported Chinese platform URLs:

```bash
npx skills add https://github.com/chaos-design/skills --skill x-tweet-fetcher
npx skills add https://github.com/chaos-design/skills --skill web-markdown
```

`html-brief` needs only the Python 3 standard library, so it installs on its
own. It accepts Markdown from `web-markdown`, a local document, or pasted text:

```bash
npx skills add https://github.com/chaos-design/skills --skill web-markdown
npx skills add https://github.com/chaos-design/skills --skill html-brief
```

### Single source of truth for install guidance

The co-install dependencies and runtime requirements shown above are declared in
each skill's `manifest.json` under an `install` block — for example, `web-markdown`
is a required dependency of `bilingual-reader` and `content-slides`. That block is
the single source of truth:

- The site's detail page renders it automatically as an **Installation guide**
  (required skills, optional skills, and runtime & setup notes), and the generated
  dataset carries it.
- Because the page is driven by the manifest rather than this README, adding or
  changing a skill's dependencies only touches that skill's `manifest.json`. This
  README's install examples stay stable and do not need a new bullet every time a
  skill's dependencies change.

To update the on-page guide: edit the skill's `install` block in
`skills/<skill>/manifest.json`, then run `npm run sync:skills` in `site/` so the
next build reflects it.

## Usage Guide

1. Choose the skill that matches the task and read its dedicated README.
2. Install the skill and any documented dependencies with `npx skills add`.
3. Provide the agent with real input, such as a URL, Markdown file, or structured
   data source supported by the skill.
4. Review the generated output under the matching test or output directory.
5. Run the validation steps documented by the skill before using the result.

For content-based workflows, the typical processing path is:

```text
raw input -> web-markdown -> normalized Markdown -> downstream skill -> final artifact
```

If content fetching, extracted text, images, code blocks, or downstream
processing fails, first verify that `web-markdown` is installed correctly and can
produce valid Markdown for the same input.

When an agent finds a required skill dependency missing, it should ask before
installing it, show the exact `npx skills add` command, and continue only after
the dependency is available. If the dependency is declined, the skill should stop
or use only a documented temporary fallback.

## Technical Architecture

```text
.
|-- skills/
|   |-- <skill-name>/
|   |   |-- SKILL.md
|   |   |-- README.md
|   |   |-- README.zh-CN.md
|   |   |-- LICENSE
|   |   `-- scripts/ or references/
|-- screenshots/
|   `-- <skill-name>/
`-- tests/
    |-- <skill-name>/
    `-- index.html
```

- `skills/<skill-name>/SKILL.md` is the canonical instruction entry point used
  by agents.
- `skills/<skill-name>/README.md` and `README.zh-CN.md` document installation,
  usage, examples, and operational guidance for users.
- `scripts/` and `references/` contain implementation helpers and detailed
  workflow guidance where a skill needs them.
- `screenshots/<skill-name>/` stores documentation screenshots for the matching
  skill.
- `tests/<skill-name>/` stores generated validation artifacts for the matching
  skill.
- `tests/index.html` links to generated HTML previews when a skill produces
  browser-viewable output.

## Development

Clone the repository and inspect the skill you want to work on:

```bash
git clone https://github.com/chaos-design/skills.git
cd skills
find skills/<skill-name> -maxdepth 2 -type f | sort
```

Keep changes scoped to the relevant skill directory, screenshot folder, or test
folder. Generated test outputs must go under `tests/<skill-name>/`. Do not
rename, delete, or reorganize unrelated skill artifacts as part of a focused
change.

Before opening a pull request, run the checks that match the files you changed.
For Python helpers, use a syntax check or the repository's configured test
command where available:

```bash
python -m py_compile skills/<skill-name>/scripts/*.py
pytest
```

For documentation-only changes, verify Markdown structure, relative links, and
any referenced screenshots or generated previews.

## Contribution Guide

We welcome issues, documentation fixes, bug reports, and skill improvements.
Please keep contributions focused and reviewable.

### Reporting Issues

Open an issue with:

- The affected skill name.
- A clear description of the expected and actual behavior.
- Reproduction steps using real, accessible inputs.
- Relevant logs, generated files, screenshots, or command output.
- Environment details such as operating system, runtime versions, and installed
  skill dependencies.

Avoid reporting failures with private, inaccessible, or placeholder inputs unless
you can provide enough detail for maintainers to reproduce the problem.

### Pull Requests

Before submitting a pull request:

- Check whether an existing issue or pull request already covers the change.
- Keep the diff focused on one skill, bug, or documentation topic.
- Update both English and Chinese documentation when user-facing behavior
  changes.
- Add or refresh generated validation artifacts under `tests/<skill-name>/` when
  the change affects output behavior.
- Preserve existing preview entries in `tests/index.html`; only add new links
  when needed.
- Include the commands you ran and any checks you could not run in the pull
  request description.

### Code and Documentation Standards

- Follow the existing style of the skill you are editing.
- Use lowercase, hyphen-separated names for frontend-facing files.
- Keep generated artifacts deterministic and self-contained.
- Use real accessible inputs for validation; do not fabricate source content,
  screenshots, or successful test results.
- Use UTC+8 for generated `Date` values, formatted as `YYYY-MM-DD HH:mm:ss`.
- Keep documentation practical: describe what the skill does, when to use it,
  how to run it, how to validate it, and known limitations.
- Add concise comments only where they explain non-obvious logic.

## Maintainers

Chaos Design maintains this repository. For project-level questions, open a
GitHub issue. For skill-specific questions, use the issue title or description
to name the affected skill so maintainers can route the report quickly.

## License

This repository is licensed under the [Apache License 2.0](./LICENSE). Each
skill directory also includes a copy of the same license for distribution.
