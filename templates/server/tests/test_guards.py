"""Guards with no tool-level test: the example tool returns no text from files."""

from __future__ import annotations

import pytest

from example_server.guards import redact_credentials


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("https://user:pw@host/repo", "https://[redacted]@host/repo"),
        ("clone https://token@host/repo now", "clone https://[redacted]@host/repo now"),
        ("https://user:p@ss@host/repo", "https://[redacted]@host/repo"),
        ("https://host/path?mail=a@b.c", "https://host/path?mail=a@b.c"),
        ("mail a@b.c", "mail a@b.c"),
    ],
)
def test_redact_credentials(text: str, expected: str) -> None:
    assert redact_credentials(text) == expected
