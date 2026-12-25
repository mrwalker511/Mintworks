"""Turn run records into case results, a printed summary and files with full transcripts."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

from harness.evals.config import EvalConfig
from harness.evals.model import Usage
from harness.evals.runner import RunRecord, Status


@dataclass(frozen=True)
class CaseResult:
    case: str
    pass_runs: int
    runs: list[RunRecord]

    @property
    def passes(self) -> int:
        return sum(run.status == "pass" for run in self.runs)

    @property
    def status(self) -> Status:
        """An error only decides the case when the missing run could have changed the result."""
        errors = sum(run.status == "error" for run in self.runs)
        if self.passes >= self.pass_runs:
            return "pass"
        return "error" if self.passes + errors >= self.pass_runs else "fail"


def group(records: list[RunRecord], pass_runs: int) -> list[CaseResult]:
    names = dict.fromkeys(record.case for record in records)
    return [CaseResult(n, pass_runs, [r for r in records if r.case == n]) for n in names]


def exit_code(results: list[CaseResult]) -> int:
    """0: every case passed. 1: a case failed. 2: no failure, but a case could not be scored."""
    statuses = {result.status for result in results}
    if "fail" in statuses:
        return 1
    return 2 if "error" in statuses else 0


def format_report(results: list[CaseResult], config: EvalConfig) -> str:
    lines = [f"agent {config.agent_model}, judge {config.judge_model}"]
    for result in results:
        count = f"{result.passes} of {len(result.runs)} runs passed"
        lines.append(f"{result.status.upper():5} {result.case}: {count}")
        lines += [line for run in result.runs for line in _problems(run)]
    passes = sum(result.status == "pass" for result in results)
    lines.append(f"{passes} of {len(results)} cases passed")
    lines += [_tokens("agent", results), _tokens("judge", results)]
    return "\n".join(lines)


def _problems(run: RunRecord) -> list[str]:
    if run.error:
        return [f"      run {run.run} error: {run.error}"]
    return [f"      run {run.run}: {c.name}: {c.detail}" for c in run.checks if c.failed]


def _tokens(role: str, results: list[CaseResult]) -> str:
    used: list[Usage] = [getattr(run, f"{role}_usage") for r in results for run in r.runs]
    total_in = sum(usage.input_tokens for usage in used)
    total_out = sum(usage.output_tokens for usage in used)
    return f"{role} tokens: {total_in} in, {total_out} out"


def save(results: list[CaseResult], config: EvalConfig, folder: Path) -> None:
    """One file per run with everything needed to check a score by hand."""
    folder.mkdir(parents=True)
    settings = config.model_dump(mode="json", exclude={"suites"})
    summary = {"settings": settings, "cases": {r.case: r.status for r in results}}
    _write(folder / "summary.json", summary)
    for run in (run for result in results for run in result.runs):
        _write(folder / f"{run.case}-{run.run}.json", {"status": run.status, **asdict(run)})


def _write(path: Path, data: object) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
