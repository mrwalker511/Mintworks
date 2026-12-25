"""Build the git repository a run starts from. The build rules are in the fixture files."""

from __future__ import annotations

import os

# Subprocesses use argv lists only, never a shell.
import subprocess  # nosec B404
from pathlib import Path
from typing import Any

from pydantic import Field

from harness.evals.cases import Strict, Text, load_yaml


class Person(Strict):
    name: Text
    email: Text


class Commit(Strict):
    id: Text
    author: Text
    date: Text
    message: Text
    write: dict[str, str] = {}
    delete: list[str] = []


class Recipe(Strict):
    name: Text
    branch: Text
    people: dict[str, Person]
    commits: list[Commit] = Field(min_length=1)
    untracked: dict[str, str] = {}
    facts: dict[str, Any] = {}


def load_recipe(path: Path) -> Recipe:
    return Recipe.model_validate(load_yaml(path))


def build_fixture(recipe: Recipe, root: Path) -> None:
    root.mkdir(parents=True)
    _git(root, "init", "-q", "-b", recipe.branch)
    for commit in recipe.commits:
        _apply(root, commit, recipe.people[commit.author])
    _write(root, recipe.untracked)


def _apply(root: Path, commit: Commit, author: Person) -> None:
    _write(root, commit.write)
    for name in commit.delete:
        _inside(root, name).unlink()
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", commit.message, env=_identity(author, commit.date))


def _write(root: Path, files: dict[str, str]) -> None:
    for name, content in files.items():
        path = _inside(root, name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8", newline="\n")


def _inside(root: Path, name: str) -> Path:
    path = (root / name).resolve()
    if not path.is_relative_to(root.resolve()):
        raise ValueError(f"fixture path leaves the repository: {name}")
    return path


def _identity(person: Person, date: str) -> dict[str, str]:
    return {
        f"GIT_{role}_{key}": value
        for role in ("AUTHOR", "COMMITTER")
        for key, value in (("NAME", person.name), ("EMAIL", person.email), ("DATE", date))
    }


def _git(root: Path, *args: str, env: dict[str, str] | None = None) -> None:
    """Run git without the caller's settings, so commit ids are the same on every machine."""
    clean = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    isolated = {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
    subprocess.run(  # noqa: S603  # nosec B603 B607
        ["git", *args],  # noqa: S607
        cwd=root,
        env={**clean, **isolated, **(env or {})},
        check=True,
        capture_output=True,
    )
