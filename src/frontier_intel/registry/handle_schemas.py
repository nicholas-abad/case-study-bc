"""[PURE] Terminal-submission schema for the web-search handle resolver (④).

The model NEVER guesses a handle from memory: found=true REQUIRES an x.com/
twitter.com profile URL it reached via web_search AND a self-confirmation that
the profile is THIS person (name + lab/field match) — the namesake guard, since
a wrong handle attributes a stranger's followers. found=false is a first-class
answer. Pydantic only; no HTTP/LLM imports.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class HandleVerdict(BaseModel):
    """One person's X-handle resolution, submitted via the terminal tool."""

    found: bool = Field(
        description="True ONLY if you found an X/Twitter profile you can CONFIRM is this "
        "exact person (name + AI-lab/field match), with its profile URL. If it might be a "
        "different person with the same name, or you're unsure, return false."
    )
    handle: str | None = Field(
        default=None, description="The X handle without '@'. Required when found=true."
    )
    profile_url: str | None = Field(
        default=None,
        description="The x.com/twitter.com profile URL. REQUIRED when found=true — an "
        "uncited handle is dropped.",
    )
    confidence: Literal["high", "med", "low"] = Field(
        default="low", description="Confidence the profile is the right person."
    )
    note: str | None = Field(
        default=None, description="One line: what confirmed this is the right person."
    )
