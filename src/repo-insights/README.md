# Repo insights

A read-only MCP server that answers questions about one local git repository: what changed recently,
how big a change was, and where the TODO notes are. It serves MCP spec 2026-07-28 only: a client that
opens with the older `initialize` handshake gets error -32022.

## Install

Needs [uv](https://docs.astral.sh/uv/) and git 2.33 or newer. From this folder:

```bash
uv sync --locked
```

## Run

Give the server the top folder of the repository to read. It speaks stdio by default:

```bash
uv run --locked repo-insights --root /path/to/repository
```

For Streamable HTTP at `http://127.0.0.1:8000/mcp`:

```bash
uv run --locked repo-insights --root /path/to/repository --http --port 8000
```

`--config FILE` reads the root and the write allow-list from a file instead; see
`config.example.toml`. `--root` wins if both are given.

## Add it to Claude Code

```bash
claude mcp add repo-insights -- uv run --locked --project "$PWD" repo-insights --root /path/to/repository
```

## Tools

All three are class read, with `readOnlyHint` true, `destructiveHint` false, `idempotentHint` true and
`openWorldHint` false.

| Tool | Purpose | Arguments (all optional) |
| --- | --- | --- |
| `recent_commits` | Recent commits, newest first: id, author name, date, subject | `limit` 1 to 100, default 10; `ref`, default `HEAD`; `path` |
| `diff_stats` | Lines added and removed per file between two commits | `base`, default `HEAD~1`; `head`, default `HEAD`; `path` |
| `find_todos` | TODO, FIXME, XXX and HACK notes in tracked files | `markers`, default all four; `path`; `limit` 1 to 500, default 100 |

- `diff_stats` counts a renamed file as one deleted and one added.
- `find_todos` reads the files on disk, so it sees uncommitted edits to tracked files. A line with two
  markers gives two matches.
- Every list says `truncated: true` when it was cut.

## Security model

The person who starts the server is trusted. The model calling it, and the repository itself, are not.

- **One repository.** The root must be the top folder of a repository. No argument can change it, and
  paths that leave it, symlinks included, are refused.
- **The repository cannot run programs.** Its config can name a pager, diff driver, fsmonitor or gpg
  program; none is ever started.
- **No network.** Every git transport is blocked, including the fetch git starts by itself when a
  partial clone lacks an object.
- **No writes.** Tools that are not read-only are not registered unless named in
  `write_allow_list`, which ships empty.
- **No option injection.** Arguments that start with `-` are refused, and refs are resolved to commit
  ids before use.
- **Less personal data.** Author emails are never returned, and credentials in URLs are redacted from
  commit subjects, author names and notes. Other secrets in those texts are not detected.
- **Bounded.** Inputs, list lengths, git output (10 MB) and git run time (30 seconds) all have limits.
- **Loopback only.** HTTP has no authentication, so there is no option to bind another address.

## Test

```bash
make check
```

That runs tests, ruff, mypy, bandit and pip-audit from `uv.lock`. After an intended change to a tool's
name, schema or hints, update the snapshot and have the diff reviewed:

```bash
UPDATE_SNAPSHOT=1 uv run --locked pytest
```
