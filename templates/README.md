# Templates

`server/` is a complete MCP server that passes its own `make check` with no edits. Its spec is
[docs/specs/server-template.md](../docs/specs/server-template.md).

## Make a server by hand

Until the generator exists, from an approved spec:

1. Copy the tracked files of `templates/server/` to the new folder.
2. Rename `example_server`, `example-server` and "Example server" everywhere, folder included. Run
   `uv lock`.
3. Write one module per tool in `tools/`, and list each in `tool_specs` in `server.py` with its
   title and hint preset. Delete `count_words`.
4. Add at least one valid call per tool to `tests/probes.json`, with the files it needs in
   `tests/fixture/`.
5. Update the snapshot, the tests and the README, then run `make check`.

## Which guard to use

| The tool | Use |
| --- | --- |
| Takes a path | `resolve_in_root` on every path argument |
| Passes an argument to a program | `reject_option` on every such argument |
| Reads a file | `read_text` with a size limit |
| Returns text it found in data | `redact_credentials` on that text |
| Uses the network | Not covered yet. Requirement S20 must be built first |
