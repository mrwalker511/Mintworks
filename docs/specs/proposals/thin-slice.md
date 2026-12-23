# Thin slice proposal: repo-insights

Status: approved by Matt at Gate 2 on 2026-12-22. The two specs now live in [docs/specs/approved/](../approved/); this page stays as the record of the proposal.

Requirement numbers (S, N, K) refer to [template-requirements.md](../../research/template-requirements.md). Gate 1 decisions in [DECISIONS.md](../../DECISIONS.md) override them where they differ. The pipeline these specs enter is in [factory.md](../factory.md).

## What is proposed

| File | What it is |
| --- | --- |
| [repo-insights.yaml](../approved/repo-insights.yaml) | Server spec: three read-only tools, all four annotations set on each |
| [repo-insights-guide.yaml](../approved/repo-insights-guide.yaml) | Skill spec: paired with the server, no scripts |
| [skills/repo-insights-guide/SKILL.md](../../../skills/repo-insights-guide/SKILL.md) | Skill outline: frontmatter, which tool to call, rules |

Eval cases for both are in a separate pull request under `evals/cases/repo-insights/` and `evals/cases/repo-insights-guide/`.

## The three tools

| Tool | What it answers | readOnlyHint | destructiveHint | idempotentHint | openWorldHint |
| --- | --- | --- | --- | --- | --- |
| `recent_commits` | What changed, who, when; optionally for one path | true | false | true | false |
| `diff_stats` | Lines added and removed per file between two commits | true | false | true | false |
| `find_todos` | TODO, FIXME, XXX and HACK notes in tracked files | true | false | true | false |

All three are class `read` in the PR tool-permission checklist, the N3 "read" row. `openWorldHint` is false because no tool touches the network or anything outside the operator's root: no fetch, pull or remote calls. The config write allow-list ships empty (S15, Gate 1).

## Safety choices worth a look

- **Root from the operator only (S17, test T3).** No input names a repository or base folder. `path` inputs are relative and confined to the root after symlinks are resolved.
- **Flag injection (S16).** Every string that reaches git is refused if it starts with `-`, in the schema (`pattern: "^[^-]"`) and again in code, and refs go after `--end-of-options`.
- **Reads that really do not write (N4 test 3).** `git status` and some diff commands can rewrite `.git/index` as a cache refresh, which the harness read-only check would see as a write. The tools run git with `GIT_OPTIONAL_LOCKS=0`, and `diff_stats` compares commits only, never the working tree.
- **No program runs from repository config.** git runs without a shell and with no pager, external diff, textconv or fsmonitor, because a repository's own config can name a program for each of those.
- **Personal data.** `recent_commits` returns author names but not email addresses. Names are enough for "who made this change", and leaving emails out keeps them out of model context.
- **Untracked files.** `find_todos` searches tracked files only, so scratch files and ignored files (which can hold secrets) are never read.
- **Bounds (S21).** Every input has a range or length limit. Lists are capped (100 commits, 500 files, 500 matches) and say `truncated: true` when cut.

## Tests the build must ship

From the [server template spec](../server-template.md), against a fixture repository:

- Every tool through an in-memory MCP client (S22), with the `tools/list` snapshot (S12).
- N4 tests 1, 2, 3, 5, 6, 7 and 8. Test 4 (destructive is honest) has no tool to run against, since there are no write tools.
- Tests from [mcp-antipatterns.md](../../research/mcp-antipatterns.md): test T1 (an argument like `--output=/tmp/x` is refused and creates no file), test T2 (`../../etc/passwd` and a symlink out of the root are refused), test T4 (an out-of-range `limit` gives `isError: true`), test S5 (a remote URL with `user:pass@` never shows in output).
- The harness checks in [harness/README.md](../../../harness/README.md): protocol, annotations, read-only with the fixture as the watched folder, and the official scenarios. The probes file needs one valid call per tool.

## Decisions this proposal asks for

All answered by Matt at Gate 2 on 2026-12-22: 1, 3 and 4 approved, and for 2 all four hints are written out ([DECISIONS.md](../../DECISIONS.md)).

1. **Approve the three tools and their inputs and outputs** as written in repo-insights.yaml.
2. **Explicit annotations in the spec format.** factory.md has each tool set `class` and `open_world` and derive the other hints from N3. This proposal also writes all four hints out (N1), and the validator would fail a spec where they disagree with `class`. The alternative is to keep the format as it is and have the generator fill hints from `class`.
3. **No author emails** in `recent_commits` output.
4. **No scripts in the skill for v0.1.** The skill template's acceptance mentions script tests (K5); with no scripts that part is empty, not failed.
5. **Where these files go once approved.** Answered on 2026-12-21: the PR that approves them moves them to `docs/specs/approved/` ([DECISIONS.md](../../DECISIONS.md)).
