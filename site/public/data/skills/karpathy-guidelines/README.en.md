# Karpathy Guidelines

A small set of behavioral guidelines that reduce common LLM coding
mistakes. It biases the model toward caution over speed: think before coding,
keep code minimal, touch only what a change requires, and end every task on a
verifiable success criterion.

## Install

```bash
npx skills add https://github.com/chaos-design/skills --skill karpathy-guidelines
```

## What it does

| Area | Rule | Why |
| --- | --- | --- |
| Think before coding | State assumptions, surface tradeoffs, ask when unclear | Avoids silently picking one interpretation of an ambiguous request |
| Simplicity first | Minimum code that solves the problem; nothing speculative | Cuts over-engineering, dead abstraction, and unrequested "flexibility" |
| Surgical changes | Touch only what the request needs; clean up only your own mess | Keeps diffs small and reviewable |
| Goal-driven execution | Turn each task into a verifiable goal, then loop until verified | Ends work on real evidence, not "make it work" |

**Tradeoff:** these guidelines bias toward caution over speed. For trivial
tasks, use judgment.

## Design

- **Pure guidelines, no tooling.** The skill is a single `SKILL.md` of
  behavioral rules. It adds no scripts, no runtime dependencies, and no
  external calls.
- **Bias toward caution.** The model is nudged to surface confusion and
  tradeoffs instead of hiding them behind confident-looking code.
- **Verifiable endings.** Every task is pushed toward a concrete success
  criterion, so the loop terminates on evidence rather than assumption.

## Requirements

- None. The skill is documentation only.

## Non-goals

- It does not replace project-specific conventions, tests, or review.
- It does not force a particular framework, language, or code style.

## License

MIT. See [`LICENSE`](https://github.com/chaos-design/skills/blob/main/skills/karpathy-guidelines/LICENSE).

