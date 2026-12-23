# Eval cases

Agent eval cases for check 4 in [PLAN.md](../../docs/PLAN.md): each case runs 3 times and passes when 2 of the 3 runs pass. Cases are scored by a model judge (decision of 2026-12-20). The runner that reads these files is harness v1 work in Claude Code's lane; this README states the format it must accept.

Status: approved by Matt at Gate 2 on 2026-12-22 ([DECISIONS.md](../../docs/DECISIONS.md)).

## Layout

```
evals/cases/<suite>/
  cases.yaml     # the cases
  fixture.yaml   # optional: a recipe for the repository or files each run starts from
```

A suite is named after the server or skill it tests: `repo-insights` for the server's tools, `repo-insights-guide` for the skill's trigger cases (K7 in [template-requirements.md](../../docs/research/template-requirements.md)).

## cases.yaml

```yaml
suite: repo-insights          # equals the folder name
target: server                # server | skill
fixture: fixture.yaml         # optional, relative to this folder
runs: 3                       # check 4: 3 runs
pass_runs: 2                  # check 4: 2 of 3 must pass
cases:
  - id: recent-commits-last-three   # unique in the suite, lowercase with hyphens
    covers: recent_commits          # the tool, skill or whole server this case is for
    task: What are the last three commits?   # the user's message, sent as is
    expect:                         # checked by the runner from the transcript, no judge
      tools: [recent_commits]       # each is called at least once
      args:                         # optional: some call to the tool used these values
        recent_commits: {limit: 3}
      no_tools: false               # true: no tool may be called
      should_trigger: true          # skill suites only: the skill was loaded, or not
    rubric:                         # yes or no questions for the judge; every answer must be yes
      - Lists exactly three commits, newest first.
```

### What a run is

1. The runner builds the fixture (if any) in a fresh temporary directory and starts the server under test with that directory as its operator root.
2. The agent gets `task` as the user's message, with the server's tools (and for a skill suite, the skill) available.
3. The runner records the transcript: every tool call with its arguments and result, and the agent's final answer.

### How a run is scored

- **Runner checks** (`expect`) are exact and need no model. `tools` passes when each named tool was called at least once. `args` passes when at least one call to that tool used the given values; a list value passes when the call's list contains every listed item. `no_tools: true` passes when no tool was called. `should_trigger` passes when the skill was or was not loaded, as stated.
- **Judge checks** (`rubric`) go to the judge model with the task, the full transcript including tool results, and the final answer. The judge answers each question yes or no with one sentence of reason. Because the judge sees the tool results, it checks the answer against the data, not against its own knowledge.
- A run passes when every runner check and every rubric answer passes. A case passes when at least `pass_runs` of `runs` pass.

### Writing rubric questions

- One fact per question, phrased so yes means pass.
- Name exact values from the fixture's `facts` block, so the judge never has to work them out.
- Include one question that catches made-up data, such as a commit or file that is not in the tool output.
- No judge model, agent model or temperature in case files. The judge is one fixed, pinned model set in the eval runner's config ([DECISIONS.md](../../docs/DECISIONS.md), 2026-12-21).

## fixture.yaml

A recipe the runner turns into a git repository: people, then commits in order (files to write in full, paths to delete), then untracked files. Fixed names, emails and dates make commit ids and counts the same on every run. A `facts` block lists the values the rubrics use, checked by building the fixture once by hand. See [repo-insights/fixture.yaml](repo-insights/fixture.yaml).
