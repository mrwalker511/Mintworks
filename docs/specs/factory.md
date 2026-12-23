# Spec: the Mintworks factory

Status: approved at Gate 1 on 2026-12-21 (see [DECISIONS.md](../DECISIONS.md)).

Requirement numbers (S1 to S24, N1 to N4, K1 to K7) refer to [template-requirements.md](../research/template-requirements.md). Gate 1 decisions are in [DECISIONS.md](../DECISIONS.md) and override any requirement text they conflict with.

## Purpose

Mintworks turns an approved spec into a tested MCP server (Python) or Agent Skill (a SKILL.md folder with scripts and assets). Every output must pass the nine checks in [PLAN.md](../PLAN.md) on Matt's machine before it ships.

## Scope for v0.1

- In: one output kind per spec (`server` or `skill`), the two templates ([server](server-template.md), [skill](skill-template.md)), the harness that runs the nine checks, and the thin slice (`repo-insights` server and `repo-insights-guide` skill).
- Out: write tools and Skills over MCP (both in [BACKLOG.md](../BACKLOG.md)), hosted runs, paid features, 2025-11-25 spec support.

## Pipeline

| Stage | What happens | Who | Output |
| --- | --- | --- | --- |
| 1. Spec | A YAML spec is written (format below) and approved | Duet drafts, Matt approves | a YAML spec file in `docs/specs/approved/` |
| 2. Validate | The spec is checked against its schema; an invalid spec stops the run | harness | pass or a list of errors |
| 3. Generate | The matching template in `templates/` is copied and filled from the spec | harness | a new folder with stubs, tests and README |
| 4. Build | Tool or script bodies are written against the generated tests | Claude Code (Duet for skill content) | code on a branch |
| 5. Check | `make check` runs checks 1 to 6 locally and in CI; evals (check 4) run on demand | harness, CI | a check report |
| 6. Review | Tool-permission review (check 7), independent AI review in a fresh session (check 8) | reviewer session, Matt | PR comments |
| 7. Accept | Matt's click-through (check 9), merge, tag | Matt | a release |

Each stage reads only the files of the stage before it, so any stage can be rerun alone.

## Spec format

Specs are YAML (decision of 2026-12-20). The schema file lives in `harness/` (Claude Code's lane); this section states what it must accept.

```yaml
kind: server            # server | skill
name: repo-insights     # S8 style for tools; K1 rules for skills
description: Read-only insight into a local git repository.
license: Apache-2.0     # K4; Apache-2.0 for open source
spec_version: "2026-07-28"   # the only value allowed in v0.1
tools:                  # server only
  - name: recent_commits
    purpose: List recent commits on the current branch.
    class: read         # write needs a config allow-list entry (Gate 1, N3)
    open_world: false   # N1, N3
    annotations:        # all four written out (Gate 2, N1)
      readOnlyHint: true
      destructiveHint: false
      idempotentHint: true
      openWorldHint: false
    inputs:
      limit: {type: integer, minimum: 1, maximum: 100, description: Number of commits.}
    output: {type: array}   # S10
pairs_with: repo-insights-guide   # optional: the skill or server this pairs with (K6)
evals:                  # check 4; K7 for skills
  - task: Summarize this week's commits.
    should_trigger: true
```

Rules the validator enforces:
- `class: write` is rejected unless the tool also has an allow-list entry in the server's config, and the run flags it for review (Gate 1, S15).
- `spec_version` must be `2026-07-28` (Gate 1).
- Every tool sets `class` and `open_world` and writes out all four hints in `annotations`. A spec whose hints disagree with `class` and `open_world` under N3 fails (Gate 2 decision of 2026-12-22).
- At least one eval task per tool, and for skills one task that should trigger and one that should not (K7).

## The nine checks

| # | Check | Tool | Runs | Requirements |
| --- | --- | --- | --- | --- |
| 1 | Tests, 80% line coverage | pytest, pytest-cov | `make check`, CI | S12, S22, N4 |
| 2 | Lint and types | ruff, mypy strict | `make check`, CI | K5 |
| 3 | MCP conformance | official conformance suite, pinned, in `harness/` | CI and locally with Node | S7, S23 |
| 4 | Agent evals, 2 of 3 runs | eval runner with a model judge | on demand, before Gate review | K7 |
| 5 | Security scan | gitleaks, bandit | `make check`, CI, pre-commit | S16 to S21 |
| 6 | Dependency audit | pip-audit against the lockfile | `make check`, CI | S1 |
| 7 | Tool-permission review | PR template checklist | PR review | S15, N1, N3 |
| 8 | Independent AI review | a fresh model session with no build context | PR review | all |
| 9 | Click-through | Matt | before merge | S24 |

## Constraints

- Local first: every check except check 8 runs on Matt's machine with free tools. No paid hosting.
- Node is a dev and CI tool only, used for check 3 (Gate 1).
- Runtime dependencies are pinned with a lockfile (Gate 1, S1). Any tool beyond `requirements-dev.txt` needs a note in DECISIONS.md first.
- Secrets come only from environment variables (S19).
- Lanes: `templates/`, `harness/`, `src/` and CI belong to Claude Code. Duet writes specs, skill content and eval cases. This spec states requirements; it does not change those folders.

## Done for v0.1

- Both templates exist and generate a project that passes `make check` with no edits.
- The thin slice passes all nine checks and is tagged v0.1.0 (Jan 1, 2027).
- A guide explains how to run the pipeline without Duet (Jan 4, 2027).

## Answered questions

Both were answered on 2026-12-21; [DECISIONS.md](../DECISIONS.md) holds the record.

1. Approved YAML specs live in `docs/specs/approved/<name>.yaml`. Proposals stay in `docs/specs/proposals/` until the PR that approves them moves them.
2. The eval judge is one fixed model, pinned to an exact version in the eval runner's config and separate from the model that built the output. The model doing the task may vary per run.
