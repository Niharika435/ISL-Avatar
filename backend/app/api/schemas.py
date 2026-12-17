"""Request shapes for the API (input validation, PRD Section 19)."""

from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

from app.core.config import MAX_GLOSS_LENGTH, MAX_GLOSSES, MAX_TEXT_LENGTH

Gloss = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_GLOSS_LENGTH)]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_TEXT_LENGTH)]


class SequenceRequest(BaseModel):
    glosses: list[Gloss] = Field(min_length=1, max_length=MAX_GLOSSES)


class GlossRequest(BaseModel):
    text: Text