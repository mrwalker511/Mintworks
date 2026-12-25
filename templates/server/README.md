# Example server

A read-only MCP server that counts the words in text files under one folder. It is the starting
point for Mintworks servers. It serves MCP spec 2026-07-28 only: a client that opens with the older
`initialize` handshake gets error -32022.

## Install

Needs [uv](https://docs.astral.sh/uv/). From this folder:

```bash
uv sync --locked
```

## Run

Give the server the one folder it may read. It speaks stdio by default:

```bash
uv run --locked example-server --root /path/to/folder
```

For Streamable HTTP at `http://127.0.0.1:8000/mcp`:

```bash
uv run --locked example-server --root /path/to/folder --http --port 8000
```

`--config FILE` reads the root and the write allow-list from a file instead; see
`config.example.toml`. `--root` wins if both are given.

## Add it to Claude Code

```bash
claude mcp add example-server -- uv run --locked --project "$PWD" example-server --root /path/to/folder
```

## Tools

| Tool | Purpose | Class | readOnlyHint | destructiveHint | idempotentHint | openWorldHint |
| --- | --- | --- | --- | --- | --- | --- |
| `count_words` | Count the words and characters in one UTF-8 text file of up to 1 MB | read | true | false | true | false |

## Security model

- **One folder.** Paths are resolved, symlinks included, and refused outside the root. Only the
  person who starts the server chooses the root.
- **Read-only by default.** A tool that does not declare `readOnlyHint: true` is not registered
  unless its name is in `write_allow_list`, which ships empty.
- **Loopback only.** HTTP has no authentication, so there is no option to bind another address. The
  Host and Origin headers are checked.
- **Strict, bounded input.** Unknown arguments, long paths and large files are refused.
- **Hints are not controls.** They inform clients. The limits above are in code.

## Test

```bash
make check
```

That runs tests, ruff, mypy, bandit and pip-audit from `uv.lock`. After an intended change to a
tool's name, schema or hints, update the snapshot and have the diff reviewed:

```bash
UPDATE_SNAPSHOT=1 uv run --locked pytest
```
