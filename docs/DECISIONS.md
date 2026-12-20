# Decisions

Format: `YYYY-MM-DD | decision | reason | decided by`

2026-12-20 | Specs are written in YAML. | Matt chose YAML at kickoff. | Matt
2026-12-20 | Model access is not a design constraint. | Matt has several LLMs available. | Matt
2026-12-20 | Agent evals are scored by a model judge. | Matt chose a model judge at kickoff. | Matt
2026-12-20 | Tool permissions are read-only by default; a write tool needs an explicit entry in the PR tool-permission checklist. | Matt chose read-only by default at kickoff; CLAUDE.md states the same rule. | Matt
2026-12-20 | OPEN: open core boundary. Suggested: keep mintworks fully Apache 2.0 and put paid pieces in a separate private repo later. | Matt is unsure; this does not block v0.1.0. | pending Matt
2026-12-20 | v0.1 serves MCP spec 2026-07-28 only; no 2025-11-25 support. | Matt's Gate 1 answer; 2026-07-28 is the current revision. | Matt
2026-12-20 | Node is allowed as a dev and CI tool only. The conformance package is pinned to an exact version and lives inside harness/. | Matt's Gate 1 answer; the official conformance suite runs on Node. | Matt
2026-12-20 | The template is built on the official Python MCP SDK v2.x, pinned with a lockfile. | Matt's Gate 1 answer; a lockfile fixes every transitive version for pip-audit and repeatable builds. | Matt
2026-12-20 | v0.1 ships read-only tools only. Any tool with readOnlyHint false must have an explicit allow-list entry in config and is flagged in review. "How to add a write tool" goes to the backlog. | Matt's Gate 1 answer. | Matt
2026-12-20 | v0.1 ships skills as folders only. "Skills over MCP" goes to the backlog. | Matt's Gate 1 answer. | Matt
