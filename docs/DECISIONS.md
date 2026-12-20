# Decisions

Format: `YYYY-MM-DD | decision | reason | decided by`

2026-12-20 | Specs are written in YAML. | Matt chose YAML at kickoff. | Matt
2026-12-20 | Model access is not a design constraint. | Matt has several LLMs available. | Matt
2026-12-20 | Agent evals are scored by a model judge. | Matt chose a model judge at kickoff. | Matt
2026-12-20 | Tool permissions are read-only by default; a write tool needs an explicit entry in the PR tool-permission checklist. | Matt chose read-only by default at kickoff; CLAUDE.md states the same rule. | Matt
2026-12-20 | OPEN: open core boundary. Suggested: keep mintworks fully Apache 2.0 and put paid pieces in a separate private repo later. | Matt is unsure; this does not block v0.1.0. | pending Matt
