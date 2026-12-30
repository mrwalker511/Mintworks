# Backlog

Work deferred past v0.1. Each item names where it came from. Matt sets priority; an item moves into the roadmap only on his approval.

| Item | Source | Notes |
| --- | --- | --- |
| How to add a write tool | Gate 1, 2026-12-20 | v0.1 is read-only only. Needs the flag and confirmation design from template-requirements.md S15 and S18, the allow-list entry in config, and the review steps for a tool with readOnlyHint false. |
| Skills over MCP | Gate 1, 2026-12-20 | v0.1 ships skills as folders only (template-requirements.md K1 to K7). Covers serving skills through the "Skills over MCP" extension. |
| OpenAPI spec as a second input | Repo review, 2026-12-29 | Port walklayer's OpenAPI-to-server path so the generator can start from an OpenAPI file as well as a YAML spec. FastMCP's free `from_openapi` is the baseline to beat: its docs say hand-curated servers work better, which is what the nine checks enforce. |
| Regeneration check in CI | Repo review, 2026-12-29 | walklayer's `regenerate --check` proves that generated files still match their spec byte for byte. Worth adding to stage 3 once the generator lands, so a hand edit to generated code is caught. |
