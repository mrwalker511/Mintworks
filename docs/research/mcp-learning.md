# What makes an MCP server good: findings

Research for the Gate 1 specs (Dec 22, 2026). Read on 2026-12-20. Repositories were read from clones of their main branch at the commit shown in brackets. Test counts are grep counts of test functions, not verified by running. No code was copied; patterns are summarized in my own words.

Companion docs: [mcp-antipatterns.md](mcp-antipatterns.md) and [template-requirements.md](template-requirements.md).

## Spec baseline

- The current revision is **2026-07-28** (`LATEST_PROTOCOL_VERSION` in [schema.ts](https://github.com/modelcontextprotocol/specification/blob/4f01812225e7f3862d9ebf19de6b8e173e253102/schema/2026-07-28/schema.ts)). It removes the `initialize` handshake and sessions, requires `server/discover`, carries version and capabilities in each request's `_meta`, replaces server-sent requests with `InputRequiredResult`, and deprecates Roots, Sampling and Logging ([changelog](https://modelcontextprotocol.io/specification/2026-07-28/changelog.md)).
- The official [Python SDK](https://github.com/modelcontextprotocol/python-sdk) (MIT, v2.4.0 [159edd3]) serves both 2025-11-25 and 2026-07-28. PyPI release state: not verified.
- Tool rules, errors and server MUSTs: [tools page](https://modelcontextprotocol.io/specification/latest/server/tools). Transport rules: [stdio](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/stdio.md), [Streamable HTTP](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/streamable-http.md). Security: [best practices](https://modelcontextprotocol.io/docs/2026-07-28/tutorials/security/security_best_practices.md).

## Tool annotations

| Hint | Meaning | Default if omitted | Citation |
| --- | --- | --- | --- |
| title | Display name; precedence is `Tool.title`, `annotations.title`, `name` | none | [schema.ts L1917-L1920](https://github.com/modelcontextprotocol/specification/blob/4f01812225e7f3862d9ebf19de6b8e173e253102/schema/2026-07-28/schema.ts#L1917-L1920) |
| readOnlyHint | Does not modify its environment | false | [schema.ts L1922-L1927](https://github.com/modelcontextprotocol/specification/blob/4f01812225e7f3862d9ebf19de6b8e173e253102/schema/2026-07-28/schema.ts#L1922-L1927) |
| destructiveHint | May make destructive updates (false: additive only). Only meaningful when not read-only | true | [schema.ts L1929-L1937](https://github.com/modelcontextprotocol/specification/blob/4f01812225e7f3862d9ebf19de6b8e173e253102/schema/2026-07-28/schema.ts#L1929-L1937) |
| idempotentHint | Repeat calls with the same arguments have no extra effect. Only meaningful when not read-only | false | [schema.ts L1939-L1947](https://github.com/modelcontextprotocol/specification/blob/4f01812225e7f3862d9ebf19de6b8e173e253102/schema/2026-07-28/schema.ts#L1939-L1947) |
| openWorldHint | Reaches an open world of external entities | true | [schema.ts L1949-L1957](https://github.com/modelcontextprotocol/specification/blob/4f01812225e7f3862d9ebf19de6b8e173e253102/schema/2026-07-28/schema.ts#L1949-L1957) |

- **Trust:** annotations are hints, "not guaranteed to provide a faithful description of tool behavior", and clients "should never make tool use decisions" on them from untrusted servers ([schema.ts L1904-L1915](https://github.com/modelcontextprotocol/specification/blob/4f01812225e7f3862d9ebf19de6b8e173e253102/schema/2026-07-28/schema.ts#L1904-L1915)). Clients MUST treat them as untrusted unless the server is trusted ([tools page](https://modelcontextprotocol.io/specification/latest/server/tools)).
- **What clients do with them:** confirmation prompts, graduated trust, UI, policy input ([MCP blog, 2026-03-16](https://blog.modelcontextprotocol.io/posts/2026-03-16-tool-annotations/)).
- The rendered anchor [schema#toolannotations](https://modelcontextprotocol.io/specification/2026-07-28/schema#toolannotations) is **not verified**: the page was too long for my reader. schema.ts is the normative source ([spec overview](https://modelcontextprotocol.io/specification/latest.md)).
- **Takeaway:** omitted hints mean the worst case, so set all four on every tool, and keep real limits in server code.

## Conformance

- The [official suite](https://github.com/modelcontextprotocol/conformance) (v0.2.0 [42652fa]) has a frozen [2026-07-28 requirement set](https://github.com/modelcontextprotocol/conformance/blob/main/requirements/2026-07-28.yaml). It tests servers by URL only; I found no stdio mode for server tests. It runs on Node.
- Run in CI by the [Python SDK](https://github.com/modelcontextprotocol/python-sdk/blob/main/.github/workflows/conformance.yml) (both wires, pinned, expected-failures baseline) and [MCP Toolbox](https://github.com/googleapis/genai-toolbox/blob/main/.github/workflows/conformance.yml) (official Action pinned by SHA). Not found in the official servers repo or the other community servers (search only).

## Comparison table

"Legacy (2025 spec)" marks a pattern that depends on sessions or the `initialize` handshake. Do not copy those.

| Name | License | Tools | Annotations | Safety | Tests | Docs | Copy | Avoid |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [git](https://github.com/modelcontextprotocol/servers/tree/main/src/git) (official, Python) [27190e1] | MIT | 15, verb-first snake_case | All four on all 15 via a `READ_ONLY` constant and a `writes(destructive, idempotent)` helper; accurate on reading | Repo path validated first; refs starting with `-` rejected; commit hooks skipped; credentials in remote URLs redacted | ~326 pytest; `tools/list` JSON snapshot; tests per spec era | Has a Security model section | Annotation helpers; tool-list snapshot; dash rejection | One 1,944-line server.py |
| [fetch](https://github.com/modelcontextprotocol/servers/tree/main/src/fetch) (official, Python) | MIT | 1 | Read-only, idempotent, openWorld true, with a comment giving the reason; accurate | Private-address guard on every request and redirect hop; robots.txt; size cap | ~402 pytest | Install, config, HTTP mode | Reason beside each hint; per-hop SSRF guard | None found |
| [time](https://github.com/modelcontextprotocol/servers/tree/main/src/time) (official, Python) | MIT | 3 | All read-only, openWorld false; accurate | Pure computation | ~98 pytest | Example questions section | Smallest complete Python example | None found |
| [filesystem](https://github.com/modelcontextprotocol/servers/tree/main/src/filesystem) (official, TypeScript) | MIT moving to Apache-2.0 | 19 | All four on all; writes split additive and destructive | Allowed directories; read-only mode omits any tool not marked read-only (fails closed); delete asks the user via elicitation with a signed, expiring state bound to the path | ~940 vitest; per-file coverage gate | Directory access control section | Fail-closed read-only mode; confirmation enforced in code | 19 tools is a wide surface; Roots support is legacy (2025 spec) |
| [memory](https://github.com/modelcontextprotocol/servers/tree/main/src/memory) (official, TypeScript) | MIT moving to Apache-2.0 | 9 | All set; creates additive, deletes destructive | Local store only | ~351 vitest | Protocol versions section | Additive versus destructive split | None found |
| [sequentialthinking](https://github.com/modelcontextprotocol/servers/tree/main/src/sequentialthinking) (official, TypeScript) | MIT moving to Apache-2.0 | 1 | Not read-only, not idempotent (keeps history); accurate | No external access | ~110 vitest | Short | Honest marking of in-memory state as a write | None found |
| [everything](https://github.com/modelcontextprotocol/servers/tree/main/src/everything) (official test server) | MIT moving to Apache-2.0 | 26 files | All four on every tool, enforced by a registration test | Fixture only | ~441 vitest | Protocol versions and auth sections | Test that fails when any tool lacks a hint | Two notification-triggering tools marked read-only (debatable) |
| [github-mcp-server](https://github.com/github/github-mcp-server) (Go, API) [df181e5] | MIT | Many, in toolsets | AST test fails any tool without explicit `ReadOnlyHint`, because unset reads as false and made agents ask approval for safe reads | `--read-only` overrides requested tools; scope-filtered tools over HTTP; output sanitizing | ~758 Go tests; 166 schema snapshots; mcp-diff workflow | Very long README plus guides | Explicit-hint test; toolsets with read-only override | README length |
| [playwright-mcp](https://github.com/microsoft/playwright-mcp) (TypeScript, browser) [8725bb0] | Apache-2.0 | ~70 in README | README lists read-only per tool; code lives in the Playwright package, so values not verified | Localhost bind; `--allowed-hosts`; `--isolated`; says `--allowed-origins` is not a security boundary | Playwright tests | Generated tool reference | Plain statement of what is not a boundary | Tool code outside the repo |
| [postgres-mcp](https://github.com/crystaldba/postgres-mcp) (Python, database) [03c9b31] | MIT | 9 | `title` plus readOnly or destructive only; openWorld left at default true; `execute_sql` annotations follow access mode | Restricted mode parses SQL (pglast), allowlists statement types, 30 s timeout | ~259 pytest | Access-mode section | Hints that follow the mode, limit enforced in code | Partial hints; Python SDK pinned below 2.0, legacy (2025 spec) |
| [genai-toolbox](https://github.com/googleapis/genai-toolbox) (Go, database) [40197b1] | Apache-2.0 | Per `tools.yaml` | Tool kinds have defaults (SQL execute defaults destructive); config can override | `--allowed-hosts`; one package per spec revision | Unit, integration, conformance in CI | Docs site | Per-revision packages; conformance with baseline | Config can claim read-only with no check in code |
| [brave-search-mcp-server](https://github.com/brave/brave-search-mcp-server) (TypeScript, search) [11c2711] | MIT | 9 | All read-only, idempotent, openWorld true, each with a spec link; a test asserts read-only | Binds 127.0.0.1, warns when bound wider without auth; DNS rebinding test; key from env | 38 test files | Transport and migration notes | Spec link per hint; bind default plus warning | HTTP sessions, legacy (2025 spec) |
| [exa-mcp-server](https://github.com/exa-labs/exa-mcp-server) (TypeScript, search) [54f2e2d] | MIT | 18 | Most set all four; `deepResearchStart` sets none; `agentRun` read-only though it starts a paid run (debatable) | API key accepted as `?exaApiKey=` in the URL | 33 test files | Good quick start | Shared hint constants | Secret in query string; missing hints; HTTP sessions, legacy (2025 spec) |
| [git-mcp-server](https://github.com/cyanheads/git-mcp-server) (TypeScript, git) [fc3a895] | Apache-2.0 | 31 | README table states each tool's hints | `GIT_BASE_DIR` from operator only; rejects `ext::` and option-like URLs; redacts credentials; confirmation for destructive ops | 21 test files | Long design doc with error table | Operator-only containment; hints in README | Per-session working directory, legacy (2025 spec) |
| [anthropics/skills](https://github.com/anthropics/skills) [c82f95b] (pdf, xlsx, webapp-testing, mcp-builder, skill-creator) | Apache-2.0 | n/a | n/a | n/a | skill-creator ships eval and description-tuning scripts | SKILL.md 95 to 485 lines; detail in reference files | Progressive disclosure; eval scripts | skill-creator near the 500-line limit |
| [obra/superpowers](https://github.com/obra/superpowers) [522986d] | MIT | n/a | n/a | n/a | Trigger tests per agent | 15 skills, 65 to 399 lines | "Use when..." descriptions that never summarize the workflow | Heavy cross-referencing |
| [vercel-labs/agent-skills](https://github.com/vercel-labs/agent-skills) [18e8440] | MIT | n/a | n/a | n/a | Discovery-index CI | 9 skills, 39 to 353 lines; rules/ folders | Short SKILL.md, rules split out | `name` does not match its folder in react-best-practices |

## server/discover and HTTP mode (servers that support 2026-07-28)

| Server | server/discover | HTTP mode |
| --- | --- | --- |
| Official git, fetch | From the Python SDK's dual-era loop; the first request picks the era ([transport.py](https://github.com/modelcontextprotocol/servers/blob/main/src/git/src/mcp_server_git/transport.py)) | `--transport streamable-http`, 127.0.0.1:3001 by default, localhost Origin check ([git README](https://github.com/modelcontextprotocol/servers/blob/main/src/git/README.md)) |
| Official filesystem | From the TypeScript SDK, both eras ([index.ts](https://github.com/modelcontextprotocol/servers/blob/main/src/filesystem/index.ts)) | `/mcp` on loopback ([AGENTS.md](https://github.com/modelcontextprotocol/servers/blob/main/AGENTS.md)) |
| github-mcp-server | From go-sdk v1.9.1; server sets only instructions ([feature-flags.md](https://github.com/github/github-mcp-server/blob/main/docs/feature-flags.md)) | Port 8082; SDK validates `Mcp-Method`, `Mcp-Name`, `Mcp-Param-*` on 2026-07-28 ([streamable-http.md](https://github.com/github/github-mcp-server/blob/main/docs/streamable-http.md)) |
| genai-toolbox | Hand-written per-revision handler ([method.go](https://github.com/googleapis/genai-toolbox/blob/main/internal/server/mcp/v20260728/method.go)) | HTTP with `--allowed-hosts` |
| git-mcp-server | From its framework (mcp-ts-core) | stdio or Streamable HTTP |

## Skills: spec rules

From [agentskills.io/specification](https://agentskills.io/specification.md): `name` 1 to 64 chars, lowercase letters, digits and single hyphens, matching the folder; `description` 1 to 1024 chars saying what and when; SKILL.md under 500 lines and about 5,000 tokens; references one level deep; validate with `skills-ref validate`.

## Top ten patterns for Mintworks, ranked

1. **Set all four annotation hints on every tool, and test it.** Omitted hints read as the worst case. A test fails when any hint is missing (github-mcp-server, official everything).
2. **Read-only by default, failing closed.** Serve only tools marked read-only unless an operator flag enables writes, keyed on the server's own hints so a new tool is excluded until it declares itself (official filesystem, github-mcp-server).
3. **Saved tool list compared in tests.** Snapshot `tools/list` (names, schemas, hints) and fail on unreviewed change (official git, github-mcp-server).
4. **Validate every argument before it reaches a command.** Reject values starting with `-`, resolve paths and confine them to an operator-set root, never a client-supplied one (official git, cyanheads git-mcp-server).
5. **Errors the model can fix return `isError: true` with a clear next step**; protocol errors only for unknown tools and malformed requests ([tools page](https://modelcontextprotocol.io/specification/latest/server/tools)).
6. **Serve spec 2026-07-28 only, through the SDK, and test on its wire.** The official git and filesystem servers serve both eras, but Mintworks v0.1 targets 2026-07-28 alone, with no 2025-11-25 support (Gate 1, [DECISIONS.md](../DECISIONS.md)).
7. **Run official conformance in CI** with `--requirements 2026-07-28`, a pinned version and an expected-failures baseline (Python SDK, MCP Toolbox). This needs an HTTP mode.
8. **Safe HTTP mode:** bind 127.0.0.1, check Origin, warn loudly when bound wider without auth; stdio stays the default (official servers, Brave).
9. **Real limits in code, not in hints:** confirmations, SQL statement allowlists, SSRF guards (official filesystem and fetch, postgres-mcp).
10. **Small skills with trigger-style descriptions:** "Use when...", detail moved to reference files, name matching folder, validated in CI (anthropics/skills, superpowers, agentskills.io).
