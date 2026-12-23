---
name: repo-insights-guide
description: Use when someone asks what changed in a git repository, who made recent commits, how big a change was, which files a commit touched, or where TODO, FIXME, XXX or HACK notes are. Keywords are recent commits, commit history, what changed, diff, lines added, lines removed, TODOs, FIXMEs.
license: Apache-2.0
---

# Repo insights guide

Status: outline, approved at Gate 2 on 2026-12-22. Wording and examples are finished during the thin slice build.

This skill pairs with the `repo-insights` MCP server. The server reads one local git repository that the operator chose when starting it. All three tools only read; none can change the repository.

## Which tool to call

| The person asks | Tool | Arguments worth setting |
| --- | --- | --- |
| What changed recently, who committed, when, which commit did something | `recent_commits` | `limit` to the number they asked for; `path` to narrow to one file or folder; `ref` for another branch |
| How big a change was, which files changed, lines added or removed | `diff_stats` | `base` and `head`; the defaults compare the latest commit with the one before it; `path` to narrow |
| Where TODO, FIXME, XXX or HACK notes are | `find_todos` | `markers` to the ones they named; `path` to narrow |

## Combining tools

- To compare against the first commit, or a commit known only by its message, call `recent_commits` first to find its id, then pass that id to `diff_stats` as `base`.
- To explain a change in words, use `recent_commits` for the message and author, and `diff_stats` for its size.

## Rules

- Report only what the tool output shows. Never fill gaps from memory or guesswork.
- When an output says `truncated: true`, say the list is cut off and offer to narrow it with `path` or a smaller range.
- When a tool returns an error, read the message, fix the argument once, and try again. If it still fails, tell the person what the server said.
- Paths are relative to the repository root. A path outside the repository is refused; say so rather than guess.
- The tools cannot commit, push, check out, edit or delete. For those requests, say the server only reads the repository.
- `find_todos` searches files tracked by git only, so a note in a new, uncommitted file will not appear.

## To finish after Gate 2

- Worked examples for each tool in `references/examples.md`, one level deep (K3).
- Final wording of the description after the trigger evals in `evals/cases/repo-insights-guide/` have run (K2, K7).
- No scripts are planned for v0.1, so `scripts/` stays empty unless Matt asks for one (K5).
