"""pre-push hook: refuse any push that updates the main branch.

pre-commit exposes the remote branch being pushed as PRE_COMMIT_REMOTE_BRANCH. When run as a
plain git hook, git passes "<local ref> <local sha> <remote ref> <remote sha>" lines on stdin.
This is a convention guard, not enforcement: `git push --no-verify` skips it.
"""

from __future__ import annotations

import os
import sys
from collections.abc import Iterable

PROTECTED = "refs/heads/main"


def targets_main(remote_refs: Iterable[str]) -> bool:
    return any(ref.strip() in (PROTECTED, "main") for ref in remote_refs)


def remote_refs_from(env: dict[str, str], stdin_lines: Iterable[str]) -> list[str]:
    if env.get("PRE_COMMIT_REMOTE_BRANCH"):
        return [env["PRE_COMMIT_REMOTE_BRANCH"]]
    refs = []
    for line in stdin_lines:
        parts = line.split()
        if len(parts) >= 3:
            refs.append(parts[2])
    return refs


def main() -> int:
    stdin = [] if sys.stdin.isatty() else sys.stdin.read().splitlines()
    if targets_main(remote_refs_from(dict(os.environ), stdin)):
        print(
            "BLOCKED: pushing to main is not allowed. Push a branch and open a pull request.",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
