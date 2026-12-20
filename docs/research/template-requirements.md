# Template requirements: MCP server and skill

Requirements for the Mintworks MCP server template and skill template, derived from [mcp-learning.md](mcp-learning.md) and [mcp-antipatterns.md](mcp-antipatterns.md) (research of 2026-12-20). Specs reference them by number. "Test" names the check that proves the requirement; antipattern ids (A1, T5 and so on) point to mcp-antipatterns.md.

Words: MUST is required for the template to pass review; SHOULD is expected unless the spec for a server says why not.

## Server template

### Protocol and SDK
- **S1.** MUST be built on the official Python MCP SDK, pinned to an exact version, and recorded in docs/DECISIONS.md before it is added to dependencies.
- **S2.** MUST serve spec 2026-07-28 and SHOULD also serve 2025-11-25 through the SDK's dual-era support. Test: the tool suite runs once per era (L6).
- **S3.** MUST NOT depend on sessions, the `initialize` handshake, server-sent requests, Roots, Sampling or Logging. State that spans calls uses explicit arguments or a random, expiring handle. Test: L1 to L5.
- **S4.** MUST answer `server/discover` with `resultType`, `ttlMs` and `cacheScope` (normally supplied by the SDK). Test: L3.

### Transports
- **S5.** stdio MUST be the default transport. Nothing but MCP messages may go to stdout; logs go to stderr. Test: S1.
- **S6.** MUST offer a Streamable HTTP mode, bound to 127.0.0.1 by default, with an Origin check that returns 403. It MUST print a warning when bound to any other address without auth. Test: S2, S3.
- **S7.** The HTTP mode MUST be usable by the official conformance suite.

### Tools
- **S8.** Tool names MUST be verb-first snake_case, 1 to 128 characters from the spec's allowed set, unique in the server. A published tool MUST NOT be renamed. Test: T5, T6.
- **S9.** Every input schema MUST be an object schema with typed, described properties. A tool with no inputs MUST use `additionalProperties: false`.
- **S10.** Every tool that returns structured data MUST declare an `outputSchema` and also return the same JSON as text. Test: T7.
- **S11.** `tools/list` MUST return tools in a fixed order. Test: T8.
- **S12.** A checked-in snapshot of `tools/list` (names, schemas, annotations) MUST be compared in tests. Any change needs a reviewed snapshot update. Test: T5.
- **S13.** Errors the model can fix (bad input, missing file, git error) MUST return `isError: true` with a message that says what to change. Protocol errors are only for unknown tools and malformed requests. Messages MUST NOT expose internal paths or stack traces. Test: T4.
- **S14.** Server code SHOULD keep one tool per module, with modules under an agreed size. Test: T9.

### Safety in code
- **S15.** The server MUST start in read-only mode: only tools marked `readOnlyHint: true` are registered. Write tools appear only when the operator passes an explicit flag. The filter MUST key on the tool's own annotation, so a new tool stays hidden until it declares itself read-only (fails closed). Test: start without the flag and assert every listed tool is read-only.
- **S16.** Every argument that reaches a command line MUST be rejected if it starts with `-`. Test: T1.
- **S17.** Every path MUST be resolved (including symlinks) and confined to a root set by the operator at launch, never by a tool argument. Test: T2, T3.
- **S18.** A destructive action MUST be confirmed in server code (for example an `InputRequiredResult` asking the user), never left to client prompts driven by hints. Test: A8.
- **S19.** Secrets MUST come only from environment variables. No tool argument, URL query string, fixture or log may hold one. Credentials found in data (such as remote URLs) MUST be redacted in output. Test: S4, S5, gitleaks in CI.
- **S20.** A tool that reaches the network MUST block private, loopback and link-local addresses, on every redirect hop. Test: S6.
- **S21.** Inputs MUST be bounded (lengths, counts, ranges) and outputs capped in size.

### Testing and CI
- **S22.** Tests MUST call tools through an in-memory MCP client, not only the Python functions, so schemas, annotations and error shapes are exercised.
- **S23.** CI MUST run the official conformance suite against the HTTP mode with `--requirements 2026-07-28`, the package pinned to an exact version, and a checked-in expected-failures baseline. It SHOULD also run `--spec-version 2025-11-25` if S2's dual-era support is kept.
- **S24.** The README MUST include: what it does, install, a config snippet for one client, a tool table (name, purpose, read or write, the four hints), the security model, and how to run tests.

## Annotation policy

Annotations are metadata that help clients decide when to ask the user. They are hints, not security controls: clients must treat them as untrusted unless they trust the server ([schema.ts L1904-L1915](https://github.com/modelcontextprotocol/specification/blob/4f01812225e7f3862d9ebf19de6b8e173e253102/schema/2026-07-28/schema.ts#L1904-L1915)). Real limits live in code (S15 to S21).

- **N1. Every tool MUST set all four hints explicitly**: `readOnlyHint`, `destructiveHint`, `idempotentHint`, `openWorldHint`. Omitted hints default to the worst case ([defaults](mcp-learning.md#tool-annotations)). Every tool SHOULD also set `title`.
- **N2. Hints live in one module as named presets** (one for read, a helper for write that takes `destructive` and `idempotent`), with a one-line comment wherever a value is not obvious.
- **N3. Mapping to the PR template's tool-permission checklist:**

| PR checklist class | readOnlyHint | destructiveHint | idempotentHint | openWorldHint |
| --- | --- | --- | --- | --- |
| read | true | false | true | true only if the tool uses the network or anything outside the operator root |
| write, additive (creates, appends) | false | false | true or false, by behavior | as above |
| write, destructive (deletes, overwrites, resets) | false | true | true or false, by behavior | as above |

  - The class in the PR table and the hints in code MUST agree. A tool with `openWorldHint: true` MUST have the checklist line "Network use is justified here" filled in.
  - When unsure, pick the more cautious value: not read-only, destructive, not idempotent, open world.
  - A tool that spends money or starts a job is a write, even if it changes no file (A4).
- **N4. Tests that verify annotations match behavior:**
  1. Presence: every tool in `tools/list` has all four hints as booleans (A1, A2).
  2. Snapshot: hint values are part of the `tools/list` snapshot (S12), so any change is reviewed.
  3. Read-only is real: each read-only tool runs against a fixture repo or temp dir, and the fixture's file hashes and git status are unchanged afterward (A3).
  4. Destructive is honest: each write tool's fixture test records whether data was removed or overwritten; if so, `destructiveHint` must be true (A5).
  5. Closed world is real: the suite runs with outbound network blocked; a tool marked `openWorldHint: false` that tries to connect fails (A7).
  6. Read-only mode fails closed: a test registers a dummy tool with no read-only hint and asserts read-only mode hides it (S15).
  7. Hints are not enforcement: each write tool is refused without its flag or confirmation (A8).
  8. No hint value may come from runtime configuration (A6).

## Skill template

- **K1.** Folder name MUST equal `name`: 1 to 64 characters, lowercase letters, digits and single hyphens ([spec](https://agentskills.io/specification.md)). Test: `skills-ref validate` in CI.
- **K2.** `description` MUST be 1 to 1024 characters and say when to use the skill, starting "Use when...", with the keywords a user would say. It MUST NOT summarize the steps.
- **K3.** SKILL.md MUST stay under 500 lines. Detail goes in `references/`, one level deep from SKILL.md.
- **K4.** `license` MUST be set (Apache-2.0 for open source).
- **K5.** Scripts go in `scripts/`, MUST declare their dependencies, print clear errors, and pass ruff, mypy strict and tests like any other code.
- **K6.** A skill that pairs with a server MUST name its tools exactly and say when to call each one.
- **K7.** Evals in `evals/cases/` MUST include at least one task that should trigger the skill and one that should not, scored 2 of 3 runs (check 4).

## Open questions for Gate 1

1. Should the template serve both spec eras (2025-11-25 and 2026-07-28), or only 2026-07-28? (S2)
2. Is Node acceptable as a local and CI tool so the official conformance suite can run? (S23)
3. Should we adopt the official Python SDK v2.x, pinned, as the base dependency? (S1)
4. Should v0.1 ship write-tool support (flag, confirmation) in the template, or stay read-only only? (S15, S18)
5. Should skills also be served over MCP (the "Skills over MCP" extension), or ship as folders only for v0.1? (K1 to K7)
