"""Grammar rules loaded from data/grammar_rules/rules.json (PRD FR-013).

The rules are DATA, not code, so an expert can review and change them without touching Python.
"""

import json
import re
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator


class RulesError(Exception):
    """Raised when the rules file is missing, unreadable, or invalid."""


class ReorderRule(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=r"^[a-z0-9_]+$")
    type: Literal["move_to_front", "move_to_end"]
    glosses: list[str] = Field(min_length=1)
    description: str = ""


class GrammarRules(BaseModel):
    model_config = ConfigDict(extra="forbid")

    note: str = ""
    schema_version: Literal[1] = 1
    status: Literal["test_only", "expert_validated"]
    validated_by: str | None = None
    drop_words: list[str] = Field(default_factory=list)
    reorder: list[ReorderRule] = Field(default_factory=list)

    @field_validator("drop_words")
    @classmethod
    def drop_words_are_single_lowercase_words(cls, words: list[str]) -> list[str]:
        for word in words:
            if not re.fullmatch(r"[a-z0-9]+", word):
                raise ValueError(f"drop word {word!r} must be one lower-case word")
        if len(set(words)) != len(words):
            raise ValueError("drop_words contains duplicates")
        return words

    @model_validator(mode="after")
    def check_consistency(self) -> "GrammarRules":
        ids = [rule.id for rule in self.reorder]
        if len(set(ids)) != len(ids):
            raise ValueError("reorder rule ids must be unique")
        if self.status == "expert_validated" and not (self.validated_by and self.validated_by.strip()):
            raise ValueError("rules marked expert_validated must name who validated them (validated_by)")
        return self

    @property
    def rules_validated(self) -> bool:
        return self.status == "expert_validated"


def load_rules(path: Path | str) -> GrammarRules:
    path = Path(path)
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise RulesError(f"rules file not found: {path}") from exc
    except json.JSONDecodeError as exc:
        raise RulesError(f"rules file is not valid JSON: {exc}") from exc
    try:
        return GrammarRules.model_validate(raw)
    except ValidationError as exc:
        raise RulesError(f"invalid rules file: {exc}") from exc