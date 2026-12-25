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
2026-12-22 | Gate 2 approved: docs/DESIGN.md, the thin slice specs (moved to docs/specs/approved/repo-insights.yaml and repo-insights-guide.yaml), the skill outline and the eval cases. | Matt's Gate 2 sign-off; his answers to the seven decisions are in the rows below. | Matt
2026-12-22 | The pipeline and stage ownership in DESIGN.md are approved. | Matt's Gate 2 answer (decision 1). | Matt
2026-12-22 | Harness v1 scope for Dec 24 to Dec 28 is approved with a fallback: the server template and eval runner come first; if time runs short, the validator and generator are checked by hand for one spec. | Matt's Gate 2 answer (decision 2); four days is tight, so the cut is agreed before it is needed. | Matt
2026-12-22 | The thin slice tools recent_commits, diff_stats and find_todos are approved with their inputs and outputs as written in repo-insights.yaml. | Matt's Gate 2 answer (decision 3); all three are read-only and bounded, with no network access and an operator-set root. | Matt
2026-12-22 | Specs write all four annotation hints out in each tool, and the validator fails a spec whose hints disagree with class and open_world (N1, N3). | Matt's Gate 2 answer (decision 4); pyproject.toml already requires every hint set explicitly, and reviewers see the exact values in the spec PR. | Matt
2026-12-22 | The eval case format in evals/cases/README.md is approved: runner checks plus judge rubrics, and a fixture recipe per suite. | Matt's Gate 2 answer (decision 5); runner checks carry the exact facts without a model, so the judge grades only the wording. | Matt
2026-12-22 | recent_commits returns author names without email addresses. | Matt's Gate 2 answer (decision 6); a name is enough to say who made a change, and emails stay out of model context. | Matt
2026-12-22 | The repo-insights-guide skill ships with no scripts in v0.1; K5 then has nothing to test for it. | Matt's Gate 2 answer (decision 7); less to build in a short window. | Matt
2026-12-22 | The Dec 24 Day 1 client check uses the official MCP Python SDK's own client (mcp.Client, the version pinned in requirements-dev.txt) only, over stdio and HTTP. This replaces the 2026-12-21 row that named the FastMCP Python client. | Matt's answer; the client is already pinned, so nothing new is installed. In mcp 2.x FastMCP is a renamed server class, so a FastMCP client would have meant the separate fastmcp package. | Matt
2026-12-25 | uv is the lockfile tool, pinned in requirements-dev.txt. It locks and runs templates/server/ and the servers made from it. It is a development tool only; servers do not need it at runtime. | It pins every dependency with hashes (S1) and exports a list that pip-audit can read. | Matt
2026-12-25 | The fixed eval judge is Claude Opus 5.5 (claude-opus-5-5). It will be pinned in the eval runner's config. | A strong, steady model that did not build the outputs; names the model for the 2026-12-21 judge decision. | Matt
