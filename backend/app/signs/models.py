
"""Data model for one sign record (PRD Section 13)."""

from pydantic import BaseModel, ConfigDict, Field, model_validator


class SignRecord(BaseModel):
    """One entry in the sign dictionary.

    A record only describes a sign. It never creates one. ``validated`` stays False
    until an ISL expert or native signer has approved the sign (PRD release gate).
    """

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, pattern=r"^[a-z0-9_]+$")
    gloss: str = Field(min_length=1, pattern=r"^[A-Z0-9_]+$")
    phrase_variants: list[str] = Field(default_factory=list)
    contexts: list[str] = Field(min_length=1)
    category: str = ""
    animation_clip: str = Field(min_length=1)
    duration_ms: int = Field(gt=0)
    validated: bool = False
    validated_by: str | None = None
    region_notes: str = ""

    @model_validator(mode="after")
    def validated_signs_need_a_validator(self) -> "SignRecord":
        if self.validated and not (self.validated_by and self.validated_by.strip()):
            raise ValueError(
                "a sign marked validated must name who validated it (validated_by)"
            )
        return self
