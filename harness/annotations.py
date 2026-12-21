"""Annotation policy checks.

Annotations are hints, not security controls. A server can lie. These checks catch missing
hints and, for filesystem writes under directories we watch, a read-only claim that is false.
Real limits belong in server code and in the tool-permission review.
"""

from __future__ import annotations

import hashlib
import os
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from harness.protocol import Probes
from harness.results import CheckResult, failed, passed
from harness.wire import post

Snapshot = dict[str, tuple[str, int, int]]


def missing_hints(tool: dict[str, Any], required: Sequence[str]) -> list[str]:
    """Hints that are absent or not a boolean. Defaults do not count: they must be explicit."""
    annotations = tool.get("annotations")
    if not isinstance(annotations, dict):
        return list(required)
    return [hint for hint in required if not isinstance(annotations.get(hint), bool)]


def check_annotations(tools: list[dict[str, Any]], required: Sequence[str]) -> list[CheckResult]:
    results: list[CheckResult] = []
    for tool in tools:
        name = f"annotations {tool.get('name')}"
        missing = missing_hints(tool, required)
        if missing:
            results.append(failed(name, f"missing or non-boolean hints: {', '.join(missing)}"))
        else:
            results.append(passed(name))
    return results


def read_only_tool_names(tools: list[dict[str, Any]]) -> list[str]:
    return [
        str(t.get("name"))
        for t in tools
        if isinstance(t.get("annotations"), dict) and t["annotations"].get("readOnlyHint") is True
    ]


def snapshot(roots: Sequence[Path]) -> Snapshot:
    """Digest, size and mtime of every file under the roots, plus every directory."""
    state: Snapshot = {}
    for root in roots:
        for dirpath, dirnames, filenames in os.walk(root):
            for dirname in dirnames:
                state[str(Path(dirpath, dirname))] = ("dir", 0, 0)
            for filename in filenames:
                path = Path(dirpath, filename)
                stat = path.stat()
                digest = hashlib.sha256(path.read_bytes()).hexdigest()
                state[str(path)] = (digest, stat.st_size, stat.st_mtime_ns)
    return state


def describe_changes(before: Snapshot, after: Snapshot) -> str:
    added = sorted(set(after) - set(before))
    removed = sorted(set(before) - set(after))
    changed = sorted(p for p in set(before) & set(after) if before[p] != after[p])
    parts = [
        f"{label}: {', '.join(items)}"
        for label, items in (("created", added), ("deleted", removed), ("modified", changed))
        if items
    ]
    return "; ".join(parts)


def check_read_only_no_writes(
    url: str, version: str, tools: list[dict[str, Any]], probes: Probes, roots: Sequence[Path]
) -> list[CheckResult]:
    """Call each read-only tool with probe arguments; the watched roots must not change."""
    results: list[CheckResult] = []
    for tool_name in read_only_tool_names(tools):
        name = f"read-only makes no writes {tool_name}"
        samples = probes.get(tool_name)
        if not samples:
            results.append(failed(name, "no probe arguments supplied for this tool (see --probes)"))
            continue
        before = snapshot(roots)
        for args in samples:
            post(url, "tools/call", {"name": tool_name, "arguments": args}, version=version)
        changes = describe_changes(before, snapshot(roots))
        if changes:
            results.append(
                failed(name, f"marked readOnlyHint but the watched directories changed ({changes})")
            )
        else:
            results.append(passed(name))
    return results
