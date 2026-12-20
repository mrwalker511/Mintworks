"""Day 1 capability test: proves Duet can add and run a test in its own lane."""

from pathlib import Path

FIXTURE = Path(__file__).with_name("capability_fixture.txt")


def test_fixture_names_project() -> None:
    # S101 is only ignored under tests/ in pyproject.toml, so it is waived here per line.
    assert FIXTURE.read_text(encoding="utf-8").strip() == "mintworks"  # noqa: S101
