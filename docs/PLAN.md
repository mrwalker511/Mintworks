# Mintworks plan

## Goal
By Jan 4, 2027, ship v0.1.0 with one MCP server and one skill passing nine checks, plus a guide to run Mintworks without Duet.

## Thin slice (approved at Gate 2, 2026-12-22)
- Server `repo-insights`: read-only git tools `recent_commits`, `diff_stats`, `find_todos`.
- Skill `repo-insights-guide`.

## Nine checks
1. Tests with 80% line coverage.
2. ruff and mypy.
3. MCP conformance.
4. Agent evals (each task passes 2 of 3 runs).
5. gitleaks and bandit.
6. pip-audit with pinned versions.
7. Tool-permission review.
8. Independent AI review in a fresh session.
9. Owner click-through.

## Lanes
- Claude owns `src/`, `harness/`, `ci/`, templates.
- Duet owns `docs/`, `skills/`, `evals/cases/`. Duet works on `duet/<topic>` branches, opens PRs, never touches main or CI.
- The owner approves every merge.

## Gates
| Gate | Date |
| --- | --- |
| Gate 1: specs | Dec 22, 2026 |
| Gate 2: design and thin slice | Dec 23, 2026 |
| Harness v1 merge | Dec 28, 2026 |
| Thin slice merge and v0.1.0 tag | Jan 1, 2027 |
| Handoff accepted | Jan 4, 2027 |
