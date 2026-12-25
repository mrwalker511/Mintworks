"""Base for tool outputs, and the cleaning applied to any text that comes from the repository."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from repo_insights.guards import redact_credentials

MAX_TEXT = 200


class Output(BaseModel):
    model_config = ConfigDict(extra="forbid")  # publishes additionalProperties: false


def clean_text(text: str) -> str:
    """Redact before cutting, so that a cut cannot leave half a credential behind."""
    return redact_credentials(text.strip())[:MAX_TEXT]
