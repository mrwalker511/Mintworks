# Mintworks reference

Lookup tables for commands, settings, formats and the permission mapping. How to use them is in [GUIDE.md](GUIDE.md). Where this file and `pyproject.toml` or the code disagree, the code wins; fix this file.

## Make targets

| Target | Runs | Notes |
| --- | --- | --- |
| `make check` | node, test, lint, types, bandit, audit, secrets | Run before every push |
| `make node` | `python -m harness node` | Node 22+ and `npx` present |
| `make test` | `pytest -q --cov --cov-report=term-missing` | Fails under 80% line coverage |
| `make lint` | `ruff check .` | Rules E, F, I, B, UP, S, SIM, line length 100 |
| `make types` | `mypy tests harness ci` (plus `src` once it has code) | mypy strict |
| `make bandit` | `bandit` on `harness`, `ci` (plus `src`) | |
| `make audit` | `pip-audit -r requirements-dev.txt` | Needs network |
| `make secrets` | `gitleaks detect --source .` | Fails if gitleaks is missing |

## Harness commands

Run as `python -m harness <command> [options]`.

| Command | Needs | What it checks |
| --- | --- | --- |
| `node` | nothing | Node 22+ and npx are present |
| `protocol` | target, `--probes` | `server/discover`, no `initialize`, `tools/list`, one call per tool, error cases (unknown tool, bad arguments, unknown method, unsupported version, header mismatch) |
| `annotations` | target | Every tool sets every required hint as a boolean |
| `readonly` | target, `--probes`, `--watch` | Tools marked `readOnlyHint: true` leave watched directories identical |
| `official` | target | Official conformance scenarios, one by one, at spec 2026-07-28 |
| `all` | target, `--probes`, `--watch` | Everything except `node` (it includes the node check inside `official`) |

| Option | Meaning |
| --- | --- |
| `--url URL` | Server already running in HTTP mode, for example `http://127.0.0.1:8000/mcp` |
| `--start CMD` | Command that starts a server; `{port}` is replaced with a free port and the server is stopped afterwards |
| `--probes FILE` | JSON object: tool name to a list of valid argument objects |
| `--watch DIR` | Directory that must not change during read-only tool calls. Repeatable |

`--url` and `--start` are mutually exclusive. Exit codes: 0 all passed, 1 at least one `FAIL`, 2 no target given.

Probes file example:

```json
{ "recent_commits": [{ "limit": 5 }], "find_todos": [{ "path": "src" }] }
```

## Settings

Everything the harness reads is in `[tool.mintworks]` in `pyproject.toml`, except the coverage number.

| Setting | Current value | Meaning |
| --- | --- | --- |
| `spec_version` | `2026-07-28` | The only MCP spec revision supported |
| `required_annotation_hints` | the four hints | Hints every tool must set |
| `conformance_package` | `@modelcontextprotocol/conformance@0.2.0` | Pinned official conformance tool |
| `node_min_major` | `22` | Minimum Node major version |
| `conformance_scenarios` | six scenarios | Official scenarios that apply to any server |
| `conformance_baseline` | `harness/conformance-baseline.yml` | Accepted conformance failures, each with a reason |
| `fail_under` (in `[tool.coverage.report]`) | `80` | Minimum line coverage |

## Spec format (YAML)

Format from [factory.md](specs/factory.md). The validator is planned for harness v1; until it exists, reviewers apply these rules by hand.

```yaml
kind: server                 # server | skill
name: repo-insights
description: Read-only insight into a local git repository.
license: Apache-2.0
spec_version: "2026-07-28"   # the only value allowed in v0.1
tools:                       # servers only
  - name: recent_commits     # verb-first snake_case, never renamed once published
    purpose: List recent commits on the current branch.
    class: read              # read | write
    open_world: false
    inputs:
      limit: {type: integer, minimum: 1, maximum: 100, description: Number of commits.}
    output: {type: array}
pairs_with: repo-insights-guide   # optional
evals:
  - task: Summarize this week's commits.
    should_trigger: true
```

Validator rules:

- `class: write` is rejected without an allow-list entry in the server's config, and is flagged for review.
- `spec_version` must be `2026-07-28`.
- Every tool sets `class` and `open_world` and writes out all four hints; a spec whose hints disagree with the mapping below fails.
- At least one eval task per tool; for skills, one task that should trigger and one that should not.
- Every input is bounded, and no input names a base folder or is named like a key, token, secret or password.

Gate 2 settled this on 2026-12-22: all four hints are written out in each tool, and the validator checks them against `class` (DESIGN.md decision 4).

## Class to hints mapping

| PR checklist class | `readOnlyHint` | `destructiveHint` | `idempotentHint` | `openWorldHint` |
| --- | --- | --- | --- | --- |
| read | true | false | true | true only if the tool uses the network or anything outside the operator root |
| write, additive | false | false | by behavior | as above |
| write, destructive | false | true | by behavior | as above |

In v0.1 a write row applies only to a tool on the config allow-list, which ships empty.

## Skill folder (SKILL.md)

Frontmatter fields used in this repo: `name` (matches the folder), `description` (starts "Use when", includes keywords), `license`. Requirements `K1` to `K7` are in [template-requirements.md](research/template-requirements.md). References stay one level deep. No scripts in v0.1.

## Eval case format

Summary of [evals/cases/README.md](../evals/cases/README.md).

| Key | Meaning |
| --- | --- |
| `suite`, `target` | Folder name; `server` or `skill` |
| `fixture` | Recipe file that builds the repository each run starts from |
| `runs`, `pass_runs` | 3 and 2: a case passes with 2 of 3 passing runs |
| `cases[].id` | Unique lowercase-with-hyphens id |
| `cases[].covers` | The tool, skill or server under test |
| `cases[].task` | The user message, sent as is |
| `cases[].expect` | Exact checks: `tools`, `args`, `no_tools`, `should_trigger` |
| `cases[].rubric` | Yes or no questions for the judge; every answer must be yes |

## CI

| Workflow | Trigger | Does |
| --- | --- | --- |
| `check` | every pull request | Python 3.12, Node 22, installs dev requirements and gitleaks v8.18.4, runs `make check` |
| `main-provenance` | every push to `main` | Fails when a commit on main's first-parent history did not come from a merged PR. Rebase merges are flagged. Reports after the fact; cannot undo a push |

Local guard: the `block-push-to-main` pre-push hook (`ci/block_push_to_main.py`) rejects pushes to `main`. `git push --no-verify` skips it, so it prevents mistakes, not misuse.

## Glossary

| Term | Meaning |
| --- | --- |
| Duet | The agent that owns `docs/`, `skills/` and `evals/cases/` |
| Gate | An owner approval point (Gate 1 specs, Gate 2 design and thin slice) |
| Thin slice | The first end to end output: `repo-insights` server plus `repo-insights-guide` skill |
| Probe | A valid sample call for a tool, used by the harness |
| Baseline | Accepted conformance failures in `harness/conformance-baseline.yml` |
| Operator root | The folder the person starting a server chooses; tools may not leave it |
