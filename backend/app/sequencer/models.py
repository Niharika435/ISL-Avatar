"""Data shapes for a sequence plan. The frontend receives exactly this as JSON."""

from typing import Literal

from pydantic import BaseModel

MissingReason = Literal["no_sign", "no_animation"]


class PlaylistItem(BaseModel):
    """One position in the gloss list.

    status "ok" -> the sign exists and has an animation.
    status "missing" -> nothing will be animated for this gloss.
    """

    position: int
    gloss: str
    status: Literal["ok", "missing"]
    reason: MissingReason | None = None
    sign_id: str | None = None
    animation_clip: str | None = None
    start_ms: int | None = None
    duration_ms: int = 0
    validated: bool = False


class SequencePlan(BaseModel):
    items: list[PlaylistItem]
    total_duration_ms: int
    transition_ms: int
    missing_count: int
    all_validated: bool