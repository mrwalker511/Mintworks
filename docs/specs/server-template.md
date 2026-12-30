# Spec: MCP server template

Status: approved at Gate 1 on 2026-12-21 (see [DECISIONS.md](../DECISIONS.md)).

Requirement numbers refer to [template-requirements.md](../research/template-requirements.md). Gate 1 decisions in [DECISIONS.md](../DECISIONS.md) override requirement text where they differ; each override is marked **Gate 1** below.

## Purpose

`templates/server/` is the starting point for every Mintworks MCP server. A project generated from it, with one example read-only tool, must pass `make check` and the conformance suite with no edits. The template lives in Claude Code's lane; this spec states what it must do.

## Layout

```
<server-name>/
  pyproject.toml        # metadata, entry point, tool config
  <lockfile>            # tool to be recorded in DECISIONS.md (Gate 1, S1)
  config.example.toml   # operator root, write allow-list (empty)
  src/<package>/
    server.py           # wiring only: registry, transports
    annotations.py      # hint presets (N2)
    guards.py           # path, argument and size guards (S16, S17, S21)
    tools/<tool>.py     # one tool per module (S14)
  tests/
    test_tools.py       # through an in-memory MCP client (S22)
    test_annotations.py # N4 tests 1 to 8
    tools_list.snapshot.json   # S12
  README.md             # S24
```

## Requirements

### Protocol and SDK
- Official Python MCP SDK v2.x, pinned to an exact version with a lockfile (S1, **Gate 1**).
- **Gate 1:** serve spec 2026-07-28 only. S2's SHOULD for 2025-11-25 is dropped for v0.1, and so is the per-era test run.
- No sessions, `initialize`, server-sent requests, Roots, Sampling or Logging (S3).
- Answer `server/discover` with `resultType`, `ttlMs` and `cacheScope` (S4).

### Transports
- stdio by default; stdout carries only MCP messages (S5).
- Streamable HTTP mode on 127.0.0.1 with an Origin check, and a warning on any other bind address without auth (S6). The conformance suite must be able to use it (S7).

### Tools
- Names, schemas, output schemas and ordering follow S8 to S11.
- A checked-in `tools/list` snapshot is compared in tests (S12).
- Fixable errors return `isError: true` with a clear message and no internal paths (S13).

### Read-only by default (**Gate 1**)
- v0.1 servers register read-only tools only. The registry keys on each tool's own `readOnlyHint`, so a tool that does not declare itself read-only stays hidden (S15, fails closed).
- A tool with `readOnlyHint: false` is registered only if it has an explicit entry in the config allow-list. The template ships with that list empty.
- Any allow-list entry is flagged in review: the PR tool-permission checklist names the tool and its class (N3), and check 7 cannot pass until Matt signs it off.
- The write-tool flag and confirmation step (S18) are not built in v0.1. They move to [BACKLOG.md](../BACKLOG.md) under "How to add a write tool".

### Safety in code
- Reject arguments starting with `-` (S16). Confine paths to an operator root set at launch (S17).
- Secrets only from environment variables; redact credentials found in data (S19).
- Block private, loopback and link-local addresses for any network tool (S20). Bound inputs and cap outputs (S21).

### Annotations
- Every tool sets all four hints and a title (N1), from presets in `annotations.py` (N2), matching its checklist class (N3).
- `tests/test_annotations.py` implements N4 tests 1 to 8. Test 7 asserts a write tool is refused when it is not on the allow-list.

### Testing and CI
- Tests call tools through an in-memory MCP client (S22).
- CI runs the official conformance suite against HTTP mode with `--requirements 2026-07-28` and a checked-in expected-failures baseline (S23). **Gate 1:** no `--spec-version 2025-11-25` run.
- The conformance package is pinned to an exact version and lives inside `harness/`, Claude Code's lane (**Gate 1**). Node is a dev and CI tool only; servers never need it at runtime.

### README
- Sections per S24: what it does, install, a config snippet for one client, a tool table with the four hints, the security model, how to run tests.

## Day 1 client check

Before any tool code is written for the thin slice, confirm that each client Matt uses can connect to a 2026-07-28 server.

- **When:** first build day (Dec 24, 2026), using the template's example server.
- **How:** for each client, add the server over stdio (and HTTP where the client supports it), list tools, and call the example tool once.
- **Record:** a table in this spec with client, version, transport, result (connects, lists tools, calls tool) and date.
- **If a client fails:** stop and bring it to Matt. Do not add 2025-11-25 support without a new decision.

| Client | Version | Transport | Connects | Lists tools | Calls tool | Date |
| --- | --- | --- | --- | --- | --- | --- |
| Official MCP Python SDK client (`mcp.Client`) | 2.4.0 | stdio | yes | yes | yes | 2026-12-24 |
| Official MCP Python SDK client (`mcp.Client`) | 2.4.0 | HTTP | yes | yes | yes | 2026-12-24 |
| Official MCP Python SDK client (`mcp.Client`), `mode="legacy"` | 2.4.0 | stdio | no, as expected (E1) | not reached | not reached | 2026-12-24 |
| Official MCP Python SDK client (`mcp.Client`), `mode="legacy"` | 2.4.0 | HTTP | no, as expected (E1) | not reached | not reached | 2026-12-24 |
| Claude Code | 2.1.358 | stdio | yes (`claude mcp list` shows Connected) | pending, Matt checks by hand | pending, Matt checks by hand | 2026-12-24 |

Results from PR #23, run on the template's example server before any thin slice tool code. The legacy rows check that the older handshake is refused, so their "no" is the intended result. E1, the same on both transports:

```
MCPError code=-32022 message='This server supports MCP 2026-07-28 only' data={'supported': ['2026-07-28'], 'requested': '2025-11-25'}
```

## Acceptance

- A project generated from the template passes `make check` and the conformance run with no edits.
- All N4 tests pass, including the read-only fail-closed test.
- The Day 1 client check table is filled in and every listed client passes.
