"""Result type shared by every harness check."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

Status = Literal["pass", "fail", "skip"]


@dataclass(frozen=True)
class CheckResult:
    name: str
    status: Status
    detail: str = ""

    @property
    def failed(self) -> bool:
        return self.status == "fail"


def passed(name: str, detail: str = "") -> CheckResult:
    return CheckResult(name, "pass", detail)


def failed(name: str, detail: str) -> CheckResult:
    return CheckResult(name, "fail", detail)


def skipped(name: str, detail: str) -> CheckResult:
    return CheckResult(name, "skip", detail)


def format_results(results: list[CheckResult]) -> str:
    lines = [
        f"{r.status.upper()}  {r.name}" + (f": {r.detail}" if r.detail else "") for r in results
    ]
    bad = sum(r.failed for r in results)
    lines.append(f"{len(results) - bad} ok, {bad} failed")
    return "\n".join(lines)
