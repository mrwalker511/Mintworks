# Mintworks harness

The harness checks a server that runs in HTTP mode against MCP spec **2026-07-28**. That spec is
stateless: there is no `initialize` handshake and no session. Every request carries the protocol
version and client capabilities in `_meta` and answers `server/discover`, `tools/list`,
`tools/call`. The harness never sends the old handshake.

Run everything with `make check`. Run one piece with `python -m harness <command>`.

## Requirements

| Need | Detail |
| --- | --- |
| Python | 3.12 or newer, then `pip install -r requirements-dev.txt` |
| **Node** | **22 or newer** with `node` and `npx` on PATH. Tested on v22.23.5. The conformance package declares no minimum, so 22 is the version we tested; the number is `node_min_major` in `pyproject.toml` |
| npm registry | The first run downloads the pinned `@modelcontextprotocol/conformance@0.2.0` through `npx --yes` (host `registry.npmjs.org`). It is cached under `~/.npm/_npx` afterwards. No global install, no `package.json` |
| Loopback | The harness starts servers on `127.0.0.1` on a free port. No other network is used |
| gitleaks | `make secrets` fails if it is missing. Install the binary from the gitleaks releases page (v8.18.4 is pinned in CI) |

Install Node 22: with nvm `nvm install 22`, with apt use NodeSource, in GitHub Actions use
`actions/setup-node@v4` with `node-version: 22` (already in `.github/workflows/check.yml`).
Check with `python -m harness node`. A missing or old Node is a failed check, never a skip.

## Run each check alone

Targets are a server already running (`--url http://127.0.0.1:8000/mcp`) or a command that starts
one (`--start "python server.py --port {port}"`, the harness fills `{port}` and stops it after).

| Check | Command | What it does |
| --- | --- | --- |
| Node | `python -m harness node` | Node 22+ and npx are present |
| Protocol | `python -m harness protocol --url URL --probes probes.json` | `server/discover`, no `initialize`, `tools/list`, one call per tool, and error cases: unknown tool, bad arguments, unknown method (404, -32601), unsupported version (400, -32022), header mismatch (400, -32020) |
| Annotations | `python -m harness annotations --url URL` | Every tool sets every hint in `required_annotation_hints`, as a boolean |
| Read-only | `python -m harness readonly --url URL --probes probes.json --watch DIR` | Each tool marked `readOnlyHint: true` is called with its probe arguments and the watched directories must be byte and mtime identical afterwards |
| Official | `python -m harness official --url URL` | Runs the official `@modelcontextprotocol/conformance` `server` scenarios listed in `pyproject.toml`, one by one, at `--spec-version 2026-07-28` |
| All | `python -m harness all --url URL --probes probes.json --watch DIR` | Everything above |

Each unit of the repo's own check has a make target too: `make node test lint types bandit audit secrets servers`.
`make servers` runs the own checks of `templates/server/` and each server in `src/` on a copy outside
the repo.
The test suite proves the harness against a throwaway fixture server (`tests/fixture_server.py`,
built with the official `mcp` SDK, not a template) in a good, a missing-hints and a lying variant.

### Probes file

A JSON object mapping each tool name to a list of **valid** argument objects. A tool with no probe
fails the protocol and read-only checks on purpose: every tool needs at least one sample call.

```json
{ "recent_commits": [{ "limit": 5 }], "find_todos": [{ "path": "src" }] }
```

## What a failure looks like

Output is one line per check, then a count. Any FAIL gives exit code 1.

```
PASS  read-only makes no writes add
FAIL  read-only makes no writes peek: marked readOnlyHint but the watched directories changed (created: /data/access.log)
2 ok, 1 failed
```

```
FAIL  annotations half_annotated: missing or non-boolean hints: destructiveHint, idempotentHint, openWorldHint
```

An official-tool failure prints the last 25 lines of the tool's report, including the check id
and the spec sentence it enforces.

## Where the numbers live

| Setting | Place |
| --- | --- |
| Line coverage minimum (80) | `[tool.coverage.report] fail_under` in `pyproject.toml`. Nowhere else |
| Required annotation hints | `required_annotation_hints` in `[tool.mintworks]` in `pyproject.toml`. Duet's policy in `docs/research/template-requirements.md` may refine it; change only this list |
| Spec version, conformance package and version, scenarios, Node minimum | `[tool.mintworks]` in `pyproject.toml` |
| Accepted conformance failures | `harness/conformance-baseline.yml`, one check per line, each with its reason |

### Which official scenarios run

The official suite is written for a reference server with fixed tool names. Scenarios that call
those tools (`tools-call-*`, `json-schema-2020-12`, `http-custom-header-server-validation`,
resource and prompt content, `input-required-result-*`) cannot pass on an ordinary server, so
they are not run. The six that apply to any server are in `conformance_scenarios`. Two checks
inside `server-stateless` need the reference server's diagnostic tool and are baselined. Two
SHOULD-level warnings count as failures once a per-check baseline exists and are baselined with
reasons. The tool fails a run when a baselined check starts passing, so delete the entry then.

## Agent evals (check 4)

```bash
make evals SUITE=repo-insights
```

This runs every case in `evals/cases/<suite>/` as its `cases.yaml` says (3 runs, 2 must pass). Each
run gets a freshly built fixture repository and its own server process. The agent is a model with the
server's tools, and for a skill suite a `load_skill` tool. Exact checks (`expect`) are done in code;
the fixed judge model answers the rubric.

**It can call a paid API** for the agent, so it is not part of `make check`.

### Setup

Each model has an entry in `[tool.mintworks.evals.models]` in `pyproject.toml` with its provider
(`anthropic`, or `openai` for any OpenAI-compatible endpoint), its base URL and the name of the
environment variable that holds its API key. Keys go in the environment, never in a file.

1. **Agent: Gemini key.** Create a key in Google AI Studio, in the project that holds the credits, and
   set it for the current shell:

   ```bash
   read -rs GEMINI_API_KEY && export GEMINI_API_KEY
   ```

   ```powershell
   $env:GEMINI_API_KEY = [Net.NetworkCredential]::new("", (Read-Host -AsSecureString "Key")).Password
   ```

   To test a Claude model instead, set `ANTHROPIC_API_KEY` and pass `--agent-model claude-opus-5-6`.

2. **Judge: llama-server.** Install llama.cpp (tested with build 13494) and download
   `gemma-4-26B-A4B-it-UD-Q4_K_M.gguf` (17 GB) from `unsloth/gemma-4-26B-A4B-it-GGUF`. Serve it with its
   **full path** and this **alias**:

   ```bash
   llama-server -m /full/path/to/gemma-4-26B-A4B-it-UD-Q4_K_M.gguf \
     --alias gemma-4-26B-A4B-it-UD-Q4_K_M --host 127.0.0.1 --port 8080 -c 16384 -np 1
   ```

   Before anything is spent, the runner asks the server which file it has loaded, then checks that
   file's name and SHA-256 against the pin in `pyproject.toml`. So run the evals on the same machine and
   system as the server (not one in WSL and the other in Windows). A wrong file, a wrong alias or no
   server is an ERROR.

Then try one case first:

```bash
python -m harness.evals repo-insights --case recent-commits-last-three
```

| Result | Exit code | Meaning |
| --- | --- | --- |
| PASS | 0 | Enough runs passed |
| FAIL | 1 | Too many runs gave a wrong answer or used the tools wrongly |
| ERROR | 2 | Runs could not be scored (network, API, timeout, refusal, crashed server, wrong judge) and they could have changed the result. Run it again; it says nothing about the server |

- Every run's tool calls, answer and judge reasons are saved in `evals/results/` (not committed). Read
  them before you trust a surprising score.
- `--agent-model` changes the model doing the task to another one listed in `pyproject.toml`. The judge
  has no flag: it is pinned in
  `[tool.mintworks.evals]` and changing it needs an entry in `docs/DECISIONS.md`.
- No fallback model is used, and a reply from any model other than the one asked for is an ERROR.
- A new suite needs an entry in `[tool.mintworks.evals.suites]` that says how to start its server.
- `make check` tests the runner itself with scripted model replies, at no cost.

## Limits you should know

- **Annotations are hints, not controls.** A server can lie. The read-only check only sees
  filesystem changes under `--watch` directories. It does not see network calls, database
  writes or writes elsewhere. Real limits belong in server code and the tool-permission review.
- The read-only check runs the tools you give it. Do not point it at a server holding data you
  care about; use a fixture directory.
- The harness does not check authentication, stdio, resources, prompts or tasks.

## Not automatable here

These are in the nine checks but cannot be a real step in `make check`:

| Check | Why | Who |
| --- | --- | --- |
| Agent evals (2 of 3 runs) | Calls a paid API and a local model; see Agent evals above | Whoever asks for the review |
| Tool-permission review | Judgement, done with the PR template checklist | Owner and reviewer |
| Independent AI review in a fresh session | A separate session by design | Owner starts it |
| Click-through | Human | Owner |

## Main-branch safeguards

Main is protected by convention, because GitHub branch protection is not available here.

- **Pre-push hook.** `pre-commit install` installs the pre-commit and pre-push hooks (see
  `default_install_hook_types`). The `block-push-to-main` hook runs `ci/block_push_to_main.py` and
  rejects any push whose remote branch is `main`. `git push --no-verify` skips it, so this is a
  guard against mistakes, not a lock.
- **CI job.** `.github/workflows/main-provenance.yml` runs on every push to `main`. For each new
  commit on main's first-parent history (a merge commit covers the branch commits it brings in) it asks GitHub which pull requests the commit belongs to and fails the job unless a
  merged PR produced that exact commit. Merge commits and squash merges pass; **rebase merges are
  flagged**, so do not use them. The job reports after the fact; it cannot undo a push.
