"""Request shapes for the API (input validation, PRD Section 19)."""

from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

from app.core.config import MAX_GLOSS_LENGTH, MAX_GLOSSES

Gloss = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=MAX_GLOSS_LENGTH,
    ),
]


class SequenceRequest(BaseModel):
    glosses: list[Gloss] = Field(min_length=1, max_length=MAX_GLOSSES)