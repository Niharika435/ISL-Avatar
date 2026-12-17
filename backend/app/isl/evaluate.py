"""Checks the translator against the reference sentence set (PRD AC-03, Section 22).

Run from the ``backend`` folder:
    python -m app.isl.evaluate            # report the gloss match rate
    python -m app.isl.evaluate --release  # also fail unless EVERYTHING is expert-approved
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, ValidationError, model_validator

from app.core.config import RULES_FILE, SENTENCES_FILE, SIGNS_FILE
from app.core.loaders import build_default_translator
from app.signs.dictionary import SignDictionary

from .rules import load_rules


class SentenceEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    text: str
    expected_glosses: list[str] | None = None
    reference: Literal["test_only", "awaiting_expert", "expert_approved"]
    approved_by: str | None = None

    @model_validator(mode="after")
    def check_reference(self) -> "SentenceEntry":
        if self.reference == "awaiting_expert" and self.expected_glosses is not None:
            raise ValueError("an awaiting_expert sentence must not have glosses yet; only an expert may supply them")
        if self.reference in ("test_only", "expert_approved") and not self.expected_glosses:
            raise ValueError(f"a {self.reference} sentence needs expected_glosses")
        if self.reference == "expert_approved" and not (self.approved_by and self.approved_by.strip()):
            raise ValueError("an expert_approved sentence must name who approved it (approved_by)")
        return self


def load_sentences(path: Path | str) -> list[SentenceEntry]:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    try:
        return [SentenceEntry.model_validate(item) for item in raw["sentences"]]
    except (ValidationError, KeyError) as exc:
        raise ValueError(f"invalid sentence file: {exc}") from exc


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Evaluate the text-to-gloss translator.")
    parser.add_argument("--release", action="store_true", help="fail unless all sentences are expert-approved")
    args = parser.parse_args(argv)

    dictionary = SignDictionary.from_file(SIGNS_FILE)
    translator = build_default_translator(dictionary)
    rules = load_rules(RULES_FILE)
    sentences = load_sentences(SENTENCES_FILE)

    checked = [s for s in sentences if s.expected_glosses is not None]
    matches = 0
    for entry in checked:
        got = translator.translate(entry.text).glosses
        ok = got == entry.expected_glosses
        matches += ok
        print(f"{'PASS' if ok else 'FAIL'}  {entry.id} [{entry.reference}] {entry.text!r}")
        if not ok:
            print(f"      expected {entry.expected_glosses}\n      got      {got}")

    waiting = [s for s in sentences if s.reference == "awaiting_expert"]
    approved = [s for s in sentences if s.reference == "expert_approved"]
    for entry in waiting:
        print(f"WAIT  {entry.id} {entry.text!r} (needs an expert-approved gloss)")

    print(f"\nGloss match rate: {matches}/{len(checked)} sentences with a reference")
    print(f"Expert-approved sentences: {len(approved)}/{len(sentences)} | grammar rules: {rules.status}")

    if matches != len(checked):
        return 1
    if args.release and (waiting or len(approved) != len(sentences) or not rules.rules_validated):
        print("RELEASE GATE FAILED: AC-03 needs every sentence expert-approved and the rules expert-validated.")
        return 1
    print("OK: every sentence with a reference matches.")
    return 0


if __name__ == "__main__":
    sys.exit(main())