# Spec: Agent Skill template

Status: approved at Gate 1 on 2026-12-21 (see [DECISIONS.md](../DECISIONS.md)).

Requirement numbers refer to [template-requirements.md](../research/template-requirements.md). Gate 1 decisions in [DECISIONS.md](../DECISIONS.md) override requirement text where they differ.

## Purpose

`templates/skill/` is the starting point for every Mintworks Agent Skill. A skill generated from it must validate, pass `make check` and pass its eval cases with no edits beyond its own content. The template folder is in Claude Code's lane; skill content under `skills/` and eval cases under `evals/cases/` are Duet's.

## Scope for v0.1

- **Gate 1:** skills ship as folders only. Serving skills over MCP is in [BACKLOG.md](../BACKLOG.md).
- First skill: `repo-insights-guide`, paired with the `repo-insights` server (thin slice, confirmed at Gate 2).

## Layout

```
skills/<skill-name>/
  SKILL.md          # frontmatter + instructions, under 500 lines (K3)
  references/       # detail, one level deep from SKILL.md (K3)
  scripts/          # Python scripts with tests (K5)
  assets/           # templates or static files the skill uses
evals/cases/<skill-name>/
  cases.yaml        # trigger and no-trigger tasks (K7)
```

## Requirements

### Frontmatter
- `name` equals the folder name: 1 to 64 characters, lowercase letters, digits and single hyphens (K1).
- `description` is 1 to 1024 characters, starts "Use when...", names the words a user would say, and does not summarize the steps (K2).
- `license: Apache-2.0` for open source skills (K4).

### Body
- SKILL.md stays under 500 lines; longer detail moves to `references/` (K3).
- A skill paired with a server names each tool exactly and says when to call it (K6). For `repo-insights-guide` that means `recent_commits`, `diff_stats` and `find_todos`, once the thin slice is confirmed.
- No secrets, tokens or personal paths in any file (S19 applies to skills too).

### Scripts
- Python 3.12, type hints on every function, ruff and mypy strict clean, with tests (K5).
- Each script declares its dependencies and prints a clear error on bad input (K5). A dependency outside `requirements-dev.txt` needs a note in DECISIONS.md first.
- Scripts are read-only unless the spec for that skill says otherwise and Matt approves it (read-only by default, decision of 2026-12-20).

### Evals
- At least one task that should trigger the skill and one that should not, each passing 2 of 3 runs with the model judge (K7, check 4).
- For a paired skill, at least one task per server tool checks that the right tool is named.

### Validation in CI
- `skills-ref validate` runs on every folder under `skills/` (K1). Adding `skills-ref` needs a DECISIONS.md note, and wiring it into CI is Claude Code's work.
- **Gap to close:** `make check` and CI collect tests and mypy only from `tests/` today, so tests under `skills/*/scripts/` and `evals/cases/` are not run. K5 needs `pyproject.toml` and the Makefile to include them. That change is in Claude Code's lane; this spec states the requirement only.

## Acceptance

- `repo-insights-guide` validates with `skills-ref`, its script tests pass under `make check`, and its eval cases pass 2 of 3 runs.
- The generated skill folder passes all checks that apply to skills (1, 2, 4, 5, 6, 8, 9).
