
"""Loads and searches the sign dictionary (PRD FR-015)."""

import json
from pathlib import Path

from pydantic import ValidationError

from .models import SignRecord


class DictionaryError(Exception):
    """Raised when the dictionary file is missing, unreadable, or contains invalid data."""


class SignDictionary:
    """A read-only collection of sign records, searchable by gloss or id.

    Lookups return None for unknown signs. The dictionary never guesses or invents a sign.
    """

    def __init__(self, records: list[SignRecord]) -> None:
        self._by_id: dict[str, SignRecord] = {}
        self._by_gloss: dict[str, SignRecord] = {}

        for record in records:
            if record.id in self._by_id:
                raise DictionaryError(f"duplicate sign id: {record.id!r}")
            if record.gloss in self._by_gloss:
                raise DictionaryError(f"duplicate gloss: {record.gloss!r}")

            self._by_id[record.id] = record
            self._by_gloss[record.gloss] = record

    @classmethod
    def from_file(cls, path: Path | str) -> "SignDictionary":
        path = Path(path)

        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError as exc:
            raise DictionaryError(f"dictionary file not found: {path}") from exc
        except json.JSONDecodeError as exc:
            raise DictionaryError(f"dictionary file is not valid JSON: {exc}") from exc

        if not isinstance(raw, dict) or not isinstance(raw.get("signs"), list):
            raise DictionaryError('dictionary file must be an object with a "signs" list')

        records: list[SignRecord] = []

        for index, item in enumerate(raw["signs"]):
            try:
                records.append(SignRecord.model_validate(item))
            except ValidationError as exc:
                raise DictionaryError(
                    f"invalid sign at position {index}: {exc}"
                ) from exc

        return cls(records)

    def __len__(self) -> int:
        return len(self._by_id)

    def get_by_id(self, sign_id: str) -> SignRecord | None:
        return self._by_id.get(sign_id)

    def get_by_gloss(self, gloss: str) -> SignRecord | None:
        """Finds a sign by gloss. Case and surrounding spaces are ignored."""
        return self._by_gloss.get(gloss.strip().upper())

    def glosses(self) -> list[str]:
        return sorted(self._by_gloss)

    def unvalidated(self) -> list[SignRecord]:
        """Signs not yet approved by an ISL expert."""
        return [r for r in self._by_id.values() if not r.validated]
