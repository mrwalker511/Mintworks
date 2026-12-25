# Example MCP server

The starting point for Mintworks MCP servers. It serves MCP spec 2026-07-28 only and has one
read-only tool. A client that opens with the older `initialize` handshake gets error -32022.

## Run

From the repo root, after `pip install -r requirements-dev.txt`:

```bash
PYTHONPATH=templates/server/src python -m example_server
```

That speaks stdio. For Streamable HTTP at `http://127.0.0.1:8000/mcp`:

```bash
PYTHONPATH=templates/server/src python -m example_server --http --port 8000
```

HTTP binds to loopback only and checks the Host and Origin headers.

## Add it to Claude Code

```bash
claude mcp add mintworks-example -- env PYTHONPATH="$PWD/templates/server/src" "$(which python)" -m example_server
```

## Tools

| Tool | Purpose | Class | readOnlyHint | destructiveHint | idempotentHint | openWorldHint |
| --- | --- | --- | --- | --- | --- | --- |
| `count_words` | Count the words and characters in a text of up to 10,000 characters | read | true | false | true | false |

## Security model

The tool works only on the text it is given: no files, no network, no subprocesses. The hints
inform clients and enforce nothing.

## Test

`make check` from the repo root runs `tests/test_example_server.py`.
