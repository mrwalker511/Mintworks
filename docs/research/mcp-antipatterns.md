# MCP antipatterns and the tests that catch them

The most common mistakes seen in the servers and skills studied for [mcp-learning.md](mcp-learning.md) (read 2026-12-20). Each has a one-line test a Mintworks harness or eval can run. Tests are described in words; no code was copied.

## Annotations

| # | Mistake | Seen in | One-line test |
| --- | --- | --- | --- |
| A1 | A tool has no annotations, so clients assume it writes, destroys and reaches the open world | exa `deepResearchStart` | For every tool in `tools/list`, assert `readOnlyHint`, `destructiveHint`, `idempotentHint` and `openWorldHint` are all present as booleans. |
| A2 | Only some hints set; the rest fall to defaults that misdescribe the tool (a database tool left openWorld true) | postgres-mcp | Same check as A1; a missing hint fails even when the set ones are right. |
| A3 | A write tool marked `readOnlyHint: true` | Not seen in a shipped tool; flagged as a risk by the [MCP blog](https://blog.modelcontextprotocol.io/posts/2026-03-16-tool-annotations/) | Run each read-only tool against a fixture (repo or temp dir) and assert its content hash and git status are unchanged afterward. |
| A4 | A tool that starts paid or long-running work marked read-only | exa `agentRun` (debatable) | Review rule: any tool that spends money, starts a job or sends a request with side effects must have `readOnlyHint: false`; the PR checklist row must say why. |
| A5 | A destructive tool marked `destructiveHint: false` | Not seen | For each write tool, the test fixture records whether a call removes or overwrites data; if it does, assert `destructiveHint` is true. |
| A6 | Hints set by configuration with no check in code that behavior matches | genai-toolbox (`tools.yaml` override) | Fail the build if any hint value comes from runtime config instead of the tool's own definition. |
| A7 | `openWorldHint: false` on a tool that makes network calls | Not seen | Run the tool suite with outbound network blocked; any tool marked openWorld false that tries to connect fails. |
| A8 | Treating hints as enforcement (no confirmation or limit in code) | Common misreading, warned against in [schema.ts](https://github.com/modelcontextprotocol/specification/blob/4f01812225e7f3862d9ebf19de6b8e173e253102/schema/2026-07-28/schema.ts#L1904-L1915) | For each write tool, a test calls it without the required confirmation or flag and asserts it is refused. |

## Tool design and errors

| # | Mistake | Seen in | One-line test |
| --- | --- | --- | --- |
| T1 | Arguments starting with `-` passed to a command line (flag injection) | Guarded against in official git | Call each tool that shells out with an argument `--output=/tmp/x` and assert an `isError` result and no file created. |
| T2 | Paths not confined to an allowed root (`../` or symlink escape) | Guarded against in official filesystem and git | Call each path-taking tool with `../../etc/passwd` and with a symlink to outside the root; assert both are refused. |
| T3 | Containment root supplied by the client instead of the operator | Avoided by cyanheads git-mcp-server | Assert no tool input schema has a property that sets the base directory. |
| T4 | Input validation failures returned as protocol errors, so the model cannot self-correct | Spec guidance on the [tools page](https://modelcontextprotocol.io/specification/latest/server/tools) | Call each tool with an out-of-range value and assert a result with `isError: true`, not a JSON-RPC error. |
| T5 | Tool list changes (rename, schema, hints) slip through review | Prevented by snapshots in official git and github-mcp-server | Compare `tools/list` output with the checked-in snapshot; fail on any difference. |
| T6 | Renaming a published tool | Forbidden in official servers [AGENTS.md](https://github.com/modelcontextprotocol/servers/blob/main/AGENTS.md) | Snapshot diff (T5) fails on any removed tool name unless the PR is labeled as a breaking change. |
| T7 | `outputSchema` declared but `structuredContent` does not match | Spec MUST | Validate every tool's `structuredContent` against its `outputSchema` in the test suite. |
| T8 | Nondeterministic `tools/list` order | Spec SHOULD | Call `tools/list` twice and assert identical order. |
| T9 | One huge server module | Official git (1,944 lines) | Fail lint if any module under the server package exceeds an agreed line count. |

## Transport and security

| # | Mistake | Seen in | One-line test |
| --- | --- | --- | --- |
| S1 | Writing logs or prints to stdout on stdio, corrupting the stream | Spec MUST NOT ([stdio](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/stdio.md)) | Start the server on stdio, run every tool, and assert every stdout line parses as JSON-RPC. |
| S2 | HTTP mode bound to 0.0.0.0 by default | Avoided by official servers and Brave | Start HTTP mode with no options and assert it listens only on 127.0.0.1. |
| S3 | No Origin check on HTTP (DNS rebinding) | Spec MUST ([Streamable HTTP](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/streamable-http.md)) | Send a request with `Origin: http://evil.example` and assert HTTP 403. The conformance scenario `dns-rebinding-protection` covers this too. |
| S4 | Secrets passed in URL query strings or tool arguments | exa (`?exaApiKey=`) | Grep docs and code for key-like query parameters, and assert no input schema property name contains key, token, secret or password. |
| S5 | Credentials echoed in tool output | Guarded against in official git (`git_remote` redacts) | Seed a fixture remote URL with `user:pass@` and assert the secret never appears in any tool output. |
| S6 | Fetching URLs without blocking private addresses (SSRF) | Guarded against in official fetch | For any open-world tool, assert a call to `http://169.254.169.254/` is refused. |

## Spec era (legacy patterns)

| # | Mistake | Seen in | One-line test |
| --- | --- | --- | --- |
| L1 | State kept per session (a working directory set by one call and used by the next). Legacy (2025 spec) | cyanheads git-mcp-server | Run the tool suite on the 2026-07-28 wire, where there are no sessions, and assert every tool works with explicit arguments. |
| L2 | HTTP session ids (`Mcp-Session-Id`). Legacy (2025 spec) | Brave, exa | On 2026-07-28, assert the server never sets `Mcp-Session-Id`. |
| L3 | Depending on `initialize` for instructions or capabilities. Legacy (2025 spec) | Pre-2026 servers generally | Send `server/discover` first and assert a valid result with `resultType`, `ttlMs` and `cacheScope`. |
| L4 | Server-sent requests (elicitation, sampling, roots). Legacy (2025 spec) | Pre-2026 servers | On 2026-07-28, assert any need for user input comes back as `InputRequiredResult`. |
| L5 | Using Roots, Sampling or Logging, deprecated in [2026-07-28](https://modelcontextprotocol.io/specification/2026-07-28/changelog.md). Legacy (2025 spec) | Official filesystem (Roots, kept for old clients) | Assert the server does not declare these capabilities on the 2026-07-28 wire. |
| L6 | Testing on a different spec revision from the one the server ships (for Mintworks v0.1, anything other than 2026-07-28) | Most community servers, which test only the 2025 wire or not at all | Run conformance with `--requirements 2026-07-28`; it must pass or match the baseline. No 2025-11-25 run (Gate 1, [DECISIONS.md](../DECISIONS.md)). |

## Skills

| # | Mistake | Seen in | One-line test |
| --- | --- | --- | --- |
| K1 | `name` does not match the folder | vercel-labs `react-best-practices` | `skills-ref validate` on every skill folder in CI. |
| K2 | Description summarizes the workflow instead of saying when to use it | Warned against by superpowers [writing-skills](https://github.com/obra/superpowers/blob/main/skills/writing-skills/SKILL.md) | Eval: give the agent a matching task and a non-matching task; assert the skill loads only for the first. |
| K3 | SKILL.md too long to load cheaply | skill-creator near the limit | Fail CI if any SKILL.md exceeds 500 lines ([spec](https://agentskills.io/specification.md)). |
| K4 | Scripts with undocumented dependencies | General risk named in the spec | Run each script in a clean venv with only declared dependencies; assert it runs. |
