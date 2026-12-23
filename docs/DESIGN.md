# Mintworks design

Status: approved by Matt at Gate 2 on 2026-12-22. His answers to the seven decisions are under "Gate 2 decisions" below and in [DECISIONS.md](DECISIONS.md).

This document shows how an approved YAML spec becomes a tested MCP server or Agent Skill, which of the nine checks run at each step, what already exists, and the work left before the v0.1.0 tag. [PLAN.md](PLAN.md) is the source of truth for the goal, the nine checks and the dates; where this document differs, PLAN.md wins.

Requirement numbers (S1 to S24, N1 to N4, K1 to K7) refer to [template-requirements.md](research/template-requirements.md). Test ids from [mcp-antipatterns.md](research/mcp-antipatterns.md) are written as "test T3" or "test S4" to keep them apart from requirement numbers. Decisions are in [DECISIONS.md](DECISIONS.md). The stage list follows [factory.md](specs/factory.md); the templates follow [server-template.md](specs/server-template.md) and [skill-template.md](specs/skill-template.md).

## Summary

- One spec, one output. A YAML spec (server or skill) goes through seven stages: spec, validate, generate, build, check, review, accept. Each stage reads only the output of the stage before it, so any stage can run again alone.
- The nine checks are spread over stages 5 to 7. Checks 1, 2, 3, 5 and 6 already run in `make check` and CI for the repo's own code. Check 4 (agent evals) needs a runner, which is harness v1 work.
- The thin slice is the `repo-insights` server (three read-only git tools) and the `repo-insights-guide` skill. Its spec, skill outline and eval cases were approved at Gate 2.
- The three questions that blocked parts of harness v1 were answered on 2026-12-21. They are listed at the end.

## Pipeline

```mermaid
flowchart LR
  A[1. Spec<br/>YAML, approved in a PR] --> B[2. Validate<br/>schema and rules]
  B --> C[3. Generate<br/>copy and fill a template]
  C --> D[4. Build<br/>tool bodies, skill content]
  D --> E[5. Check<br/>checks 1 to 6]
  E --> F[6. Review<br/>checks 7 and 8]
  F --> G[7. Accept<br/>check 9, merge, tag]
```

| Stage | Input | Output | Who | Requirements it enforces | Exists today |
| --- | --- | --- | --- | --- | --- |
| 1. Spec | A need | YAML spec in a PR | Duet drafts, Matt approves | S8 to S11 (tool shape), N1 and N3 (class and hints), K1, K2, K4 (skill frontmatter) | Format in factory.md; first instance is the thin slice proposal |
| 2. Validate | Spec | Pass, or a list of errors; a failed spec stops the run | harness | S2 (`spec_version` is 2026-07-28), S15 (write class only with an allow-list entry), N1 and N3 (hints set and agree with class), S21 (every input bounded), test T3 (no input sets a base folder), test S4 (no input named like a key, token, secret or password), K7 (eval tasks present) | No. Schema and validator are harness v1 |
| 3. Generate | Valid spec and `templates/` | New project folder | harness | S14 (one tool per module), N2 (annotation presets), S12 (`tools/list` snapshot), N4 (test stubs 1 to 8), S24 (README skeleton), probes file for the harness | No. `templates/` is empty |
| 4. Build | Generated project | Working code and skill content on a branch | Claude Code for code; Duet for skill text | S13 (fixable errors as `isError`), S16 (no leading `-`), S17 (confined paths), S19 (secrets from env, redaction), S21 (caps) | Per project |
| 5. Check | Built branch | Check report | `make check`, CI, eval runner | Checks 1 to 6, below | Partly; see the next table |
| 6. Review | PR | Review comments, permission sign-off | Reviewer session, Matt | Check 7 (S15, N1, N3), check 8 | PR template checklist exists |
| 7. Accept | Approved PR | Merge, then a tag for a release | Matt | Check 9 (S24 README as the guide) | Manual |

Rules that hold across stages:

- Read-only by default (decision of 2026-12-20, Gate 1). A tool with `readOnlyHint: false` is registered only with an entry in the config allow-list, which ships empty, and is flagged in review (S15). v0.1 has no write tools.
- MCP spec 2026-07-28 only, no 2025-11-25 support (Gate 1, S2, S23).
- Official Python SDK v2.x, pinned with a lockfile (Gate 1, S1). Node only as a dev and CI tool inside `harness/` (Gate 1).
- Skills ship as folders only (Gate 1, K1 to K7).
- Annotations are hints, not controls. Real limits live in server code (S15 to S21), and the harness says so in its own README.

## The nine checks

| # | Check | Runs | Requirements | State on Dec 21 |
| --- | --- | --- | --- | --- |
| 1 | Tests, 80% line coverage | `make test`, CI | S12, S22, N4 | Runs for `harness/`, `ci/`, `src/`. Generated projects need the same gate |
| 2 | ruff and mypy strict | `make lint`, `make types`, CI | K5 | ruff covers the whole repo; mypy strict covers `tests/`, `harness/`, `ci/`, and `src/` once it has code |
| 3 | MCP conformance | `python -m harness all`, CI | S4, S6, S7, S23, N4 | Built (PR 13): protocol, annotations, read-only and six official scenarios with a baseline. Needs each server's HTTP mode (S6, S7) and a probes file |
| 4 | Agent evals, 2 of 3 runs | Eval runner, on demand before review | K7 | Not built. Design below; case format proposed with the thin slice evals |
| 5 | gitleaks and bandit | `make secrets`, `make bandit`, CI, pre-commit | S16 to S21 | Runs |
| 6 | pip-audit, pinned versions | `make audit`, CI | S1 | Runs against `requirements-dev.txt`. Generated servers audit their lockfile; the lockfile tool is not chosen yet |
| 7 | Tool-permission review | PR template checklist | S15, N1, N3 | Checklist exists. Class in the PR table and hints in code must agree (N3) |
| 8 | Independent AI review | A fresh session with no build context | All | Manual, started by Matt |
| 9 | Owner click-through | Matt, following the README | S24 | Manual |

### Gaps that block a check today

- **Tests outside `tests/` are not collected.** `pyproject.toml` sets `testpaths` and mypy `files` to `tests/` and the harness folders only, so tests under `skills/*/scripts/` and `evals/cases/` do not run in `make check` (K5). The fix is in Claude Code's lane.
- **No spec validator or generator.** Stages 2 and 3 do not exist, so a spec cannot yet become a project.
- **No eval runner.** Check 4 cannot run.
- **No lockfile tool recorded.** S1 asks for it in DECISIONS.md before it is added.
- **skills-ref not adopted.** K1 is tested by `skills-ref validate`; adding it needs a DECISIONS.md note, and wiring it into CI is Claude Code's work.

## Evals (check 4)

The case format is in `evals/cases/README.md` with the thin slice evals, approved at Gate 2. In short:

- Cases live in `evals/cases/<suite>/cases.yaml`, with an optional `fixture.yaml` recipe for the repository each run starts from. Fixed authors and dates make commit ids and counts the same on every run.
- Each case runs 3 times and passes when 2 runs pass (PLAN.md check 4, K7).
- A run is scored two ways. **Runner checks** are exact and need no model: which tools were called, with which arguments, and for a skill suite whether the skill loaded. **Judge checks** are yes or no rubric questions; the judge sees the task, the full transcript with tool results, and the answer, so it checks facts against the data. A run passes when both pass.
- Case files name no model. The judge is one fixed model, pinned in the eval runner's config and separate from the model that built the output; the model playing the agent may vary per run (answered question 2).
- Skill suites need at least one task that should trigger and one that should not (K7), and one task per paired server tool ([skill-template.md](specs/skill-template.md)).

## Thin slice

Approved at Gate 2 and kept in `docs/specs/approved/`, with the outline `skills/repo-insights-guide/SKILL.md`:

| Tool | Answers | Hints (read, destructive, idempotent, open world) |
| --- | --- | --- |
| `recent_commits` | What changed, who, when, optionally for one path | true, false, true, false |
| `diff_stats` | Lines added and removed per file between two commits | true, false, true, false |
| `find_todos` | TODO, FIXME, XXX and HACK notes in tracked files | true, false, true, false |

All three are class `read` (N3). `openWorldHint` is false because nothing reaches the network or leaves the operator's root. The root comes only from the operator (S17, test T3), every string bound for git is refused if it starts with `-` (S16), and git runs with `GIT_OPTIONAL_LOCKS=0` and no pager, external diff, textconv or fsmonitor, so a read never rewrites `.git/index` (N4 test 3) and repository config cannot start a program.

## Roadmap to v0.1.0

Dates are from PLAN.md. Matt approved the work under each date at Gate 2 on 2026-12-22.

| Date | Milestone | Work | Lane |
| --- | --- | --- | --- |
| Dec 22 | Gate 1: specs | factory.md, server-template.md, skill-template.md approved | Matt |
| Dec 23 | Gate 2: design and thin slice | This document, the thin slice spec and skill outline, and the eval cases approved; open questions answered | Matt; Duet updates docs |
| Dec 24 | Day 1 client check | Each listed client connects to the template's example server over stdio and HTTP, lists tools and calls one ([server-template.md](specs/server-template.md)). A failure stops work and goes to Matt | Claude Code runs it; Duet records results in the spec |
| Dec 24 to Dec 28 | Harness v1 | Spec schema and validator (stage 2); generator (stage 3); `templates/server/` and `templates/skill/`; eval runner (check 4); test and mypy collection for `skills/` and `evals/cases/` (K5); lockfile tool chosen and recorded (S1); skills-ref decision (K1) | Claude Code; Duet drafts DECISIONS.md notes |
| Dec 28 | Harness v1 merged | A generated example server passes `make check` and the conformance run with no edits | Matt merges |
| Dec 28 to Jan 1 | Thin slice built | Generate `repo-insights` from the approved spec; write tool bodies and N4 tests; finish the skill text and `references/`; run all nine checks; fresh-session review; click-through | Claude Code (server); Duet (skill, evals); Matt (checks 7 and 9) |
| Jan 1 | Thin slice merged, v0.1.0 tagged | Both outputs pass the nine checks; Matt tags | Matt |
| Jan 4 | Handoff accepted | A guide to run Mintworks without Duet | Duet drafts in `docs/`; Matt accepts |

### Risks

- **Harness v1 is the largest piece and has four days.** If it slips, the thin slice has less than four days before Jan 1. The fallback agreed at Gate 2: the server template and eval runner come first, and if time runs short the validator and generator are checked by hand for one spec.
- **A client fails the Day 1 check.** The spec says stop and bring it to Matt; supporting 2025-11-25 would need a new decision.
- **Eval noise.** 2 of 3 runs absorbs some, and runner checks (no model) carry the exact facts, but a weak judge can still pass a wrong answer. The fixed, pinned judge keeps scores comparable, and changing it needs a re-run (answered question 2).
- **Conformance baseline drift.** The baseline fails a run when a baselined check starts passing, so it needs a small edit whenever the package or SDK pin moves.

## Gate 2 decisions

Matt answered all seven on 2026-12-22; [DECISIONS.md](DECISIONS.md) holds the record.

1. **Pipeline and stage ownership above:** approved.
2. **Harness v1 scope in the roadmap for Dec 24 to Dec 28:** approved with the fallback named under Risks. The server template and eval runner come first; if time runs short, the validator and generator are checked by hand for one spec.
3. **Thin slice tools, inputs and outputs** (`docs/specs/approved/repo-insights.yaml`): approved as written.
4. **Spec format:** all four hints are written out in each tool, and the validator fails a spec whose hints disagree with `class` (N1, N3). factory.md and REFERENCE.md now say so.
5. **Eval case format** (runner checks plus judge rubrics, and a fixture recipe per suite): approved.
6. **`recent_commits` returns author names without email addresses:** approved.
7. **The skill ships with no scripts in v0.1** (K5 then has nothing to test): approved.

## Answered questions

All three were answered on 2026-12-21; [DECISIONS.md](DECISIONS.md) holds the record.

1. **Where do approved YAML specs live?** In `docs/specs/approved/<name>.yaml`. Proposals stay in `docs/specs/proposals/` until the PR that approves them moves them. Matt left this choice to Duet.
2. **Is the judge model fixed or picked per run?** Fixed: one judge model, pinned to an exact version in the eval runner's config and separate from the model that built the output. The model playing the agent may vary per run. Changing the judge needs a dated DECISIONS.md entry and one re-run of the eval suites.
3. **Which MCP clients does Matt use?** For the Dec 24 check, the official MCP Python SDK's own client (`mcp.Client`, the version pinned in `requirements-dev.txt`) only, over stdio and HTTP, as listed in server-template.md. This replaced the FastMCP client on 2026-12-22. The server and the client come from the same SDK, so the check shows the template works with that client, not with a separately built one.
