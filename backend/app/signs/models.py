"""Data model for one sign record (PRD Section 13)."""

from typing import Annotated

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)

PhraseVariant = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=64),
]


class SignRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, pattern=r"^[a-z0-9_]+$")
    gloss: str = Field(min_length=1, pattern=r"^[A-Z0-9_]+$")
    phrase_variants: list[PhraseVariant] = Field(default_factory=list)
    contexts: list[str] = Field(min_length=1)
    category: str = ""
    animation_clip: str = Field(min_length=1)
    duration_ms: int = Field(gt=0)
    validated: bool = False
    validated_by: str | None = None
    region_notes: str = ""

    @model_validator(mode="after")
    def validated_signs_need_a_validator(self) -> "SignRecord":
        if self.validated and not (
            self.validated_by and self.validated_by.strip()
        ):
            raise ValueError(
                "a sign marked validated must name who validated it (validated_by)"
            )
        return self