# Decisions

Format: `YYYY-MM-DD | decision | reason | decided by`

2026-12-20 | Specs are written in YAML. | Matt chose YAML at kickoff. | Matt
2026-12-20 | Model access is not a design constraint. | Matt has several LLMs available. | Matt
2026-12-20 | Agent evals are scored by a model judge. | Matt chose a model judge at kickoff. | Matt
2026-12-20 | Tool permissions are read-only by default; a write tool needs an explicit entry in the PR tool-permission checklist. | Matt chose read-only by default at kickoff; CLAUDE.md states the same rule. | Matt
2026-12-20 | OPEN: open core boundary. Suggested: keep mintworks fully Apache 2.0 and put paid pieces in a separate private repo later. | Matt is unsure; this does not block v0.1.0. | pending Matt
2026-12-20 | Added `mcp==2.4.0` (official MCP Python SDK) to requirements-dev.txt. | Only the throwaway fixture server in tests/ uses it, to prove the conformance runner against a real SDK-built server. The harness itself uses the standard library. | Matt approved the SDK in the phase 2a prompt
2026-12-20 | Harness checks MCP spec 2026-07-28 only (stateless, `server/discover`, no `initialize`). | Current spec per Matt; the official conformance tool 0.2.0 and mcp 2.4.0 both serve it. | Matt
2026-12-20 | Main is protected by convention: pre-push hook plus a CI job flagging commits not from a merged PR. Merge commits or squash only, no rebase merges. | GitHub branch protection is unavailable on this private repo. | Matt
2026-12-20 | Conformance runs six official scenarios that apply to any server, plus a per-check baseline in harness/conformance-baseline.yml. | The rest of the official suite expects the reference server's fixed tool names. | Claude, for Matt to confirm
