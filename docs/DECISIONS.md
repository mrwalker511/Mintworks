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
2026-12-21 | Gate 1 specs approved: docs/specs/factory.md, server-template.md and skill-template.md. | Matt's Gate 1 sign-off; the specs' open questions are answered in the rows below. | Matt
2026-12-21 | The eval judge is one fixed model, pinned to an exact version in the eval runner's config and separate from the model that built the output. The model doing the task may vary per run. Changing the judge needs a dated entry here and one re-run of the eval suites on the new judge. | Scores stay comparable from run to run, so a drop means the output got worse, not that the judge changed; a separate judge does not grade its own work. | Matt
2026-12-21 | The Dec 24 Day 1 client check covers the FastMCP Python client only, over stdio and HTTP. | Matt's answer; it is the only client listed in server-template.md. | Matt
2026-12-21 | Approved YAML specs live in docs/specs/approved/<name>.yaml. Proposals stay in docs/specs/proposals/ and move to approved/ in the PR that approves them. | docs/ is already in Duet's lane and under owner review, so no lane changes; a top-level specs/ folder would need a new owner. | Duet; Matt left the choice to Duet
