"""Build the fixture repository. Fixed people and dates make commit ids the same every time.

Also runs as a command, for pointing the harness at it: python tests/fixture_repo.py DIR
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

SECRET = "hunter2"  # noqa: S105
CREDENTIAL_URL = f"https://user:{SECRET}@example.com/repo.git"
APP_1 = '"""App."""\n\n# TODO: name the app\n'
APP_2 = f"{APP_1}# FIXME: TODO twice\n# see {CREDENTIAL_URL} XXX\nTODOS = 1\n"


def git(repo: Path, *args: str, date: str = "2026-12-01T10:00:00Z") -> str:
    env = {
        **os.environ,
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_AUTHOR_DATE": date,
        "GIT_COMMITTER_DATE": date,
    }
    person = ["-c", "user.name=Ada Lane", "-c", "user.email=ada@example.com"]
    command = ["git", *person, *args]
    done = subprocess.run(command, cwd=repo, env=env, check=True, capture_output=True, text=True)
    return done.stdout.strip()


def commit(repo: Path, message: str, files: dict[str, str | bytes | None], date: str) -> str:
    """Write or, for None, delete each file, then commit everything."""
    for name, content in files.items():
        path = repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        if content is None:
            path.unlink()
        else:
            path.write_bytes(content if isinstance(content, bytes) else content.encode())
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", message, date=date)
    return git(repo, "rev-parse", "HEAD")


def build(repo: Path) -> Path:
    repo.mkdir(parents=True, exist_ok=True)
    git(repo, "init", "-q", "-b", "main")
    commit(repo, "Add app", {"src/app.py": APP_1, "old.txt": "a\nb\n"}, "2026-12-01T10:00:00Z")
    message = f"Pull from {CREDENTIAL_URL}\n\nBody is not returned."
    commit(repo, message, {"src/app.py": APP_2}, "2026-12-02T12:00:00+02:00")
    changes: dict[str, str | bytes | None] = {"old.txt": None, "ü.md": "x\n"}
    changes["logo.bin"] = b"\0TODO\0"
    commit(repo, "Replace old notes", changes, "2026-12-03T10:00:00Z")
    git(repo, "remote", "add", "origin", CREDENTIAL_URL)
    (repo / "scratch.txt").write_text("TODO: untracked\n", encoding="utf-8")
    return repo.resolve()


if __name__ == "__main__":
    build(Path(sys.argv[1]))
