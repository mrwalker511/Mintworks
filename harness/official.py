"""Run the official MCP conformance tool (Node) against a server URL."""

from __future__ import annotations

import re
import shutil

# Subprocesses use argv lists only, never a shell.
import subprocess  # nosec B404
from pathlib import Path

from harness.config import HarnessConfig
from harness.results import CheckResult, failed, passed

ANSI = re.compile(r"\x1b\[[0-9;]*m")
TAIL_LINES = 25


def check_node(min_major: int) -> CheckResult:
    """Fail with exact instructions when Node or npx is missing or too old."""
    name = "node requirement"
    node, npx = shutil.which("node"), shutil.which("npx")
    if not node or not npx:
        return failed(
            name, f"node and npx not found. Install Node {min_major}+ (see harness/README.md)"
        )
    out = _run([node, "--version"], 15)
    match = re.match(r"v(\d+)\.", out.stdout.strip())
    if not match or int(match.group(1)) < min_major:
        return failed(name, f"found Node {out.stdout.strip() or 'unknown'}, need {min_major}+")
    return passed(name, out.stdout.strip())


def _run(argv: list[str], timeout_s: int) -> subprocess.CompletedProcess[str]:
    """Run an argv list (never a shell string) built only from config and resolved binaries."""
    return subprocess.run(argv, capture_output=True, text=True, timeout=timeout_s, check=False)  # noqa: S603  # nosec B603


def tail(text: str, lines: int = TAIL_LINES) -> str:
    return "\n".join(ANSI.sub("", text).strip().splitlines()[-lines:])


def run_scenario(
    url: str, scenario: str, config: HarnessConfig, timeout_s: int = 120
) -> CheckResult:
    name = f"official {scenario}"
    npx = shutil.which("npx")
    if not npx:
        return failed(name, "npx not found")
    command = [
        npx, "--yes", config.conformance_package, "server",
        "--url", url, "--scenario", scenario, "--spec-version", config.spec_version,
        "--expected-failures", str(Path(config.conformance_baseline)),
    ]  # fmt: skip
    try:
        done = _run(command, timeout_s)
    except subprocess.TimeoutExpired:
        return failed(name, f"timed out after {timeout_s}s")
    if done.returncode == 0:
        return passed(name)
    return failed(name, tail(done.stdout + "\n" + done.stderr))


def run_official(url: str, config: HarnessConfig) -> list[CheckResult]:
    node = check_node(config.node_min_major)
    if node.failed:
        return [node]
    return [node, *(run_scenario(url, s, config) for s in config.conformance_scenarios)]
